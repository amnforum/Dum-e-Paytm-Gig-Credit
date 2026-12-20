"""Train both models. JAX is needed only here, not to run the portal.

The maker of the Neural Loan learns by living through loans on 16,000 workers, whose incomes match published Indian figures.

Every step of the simulated loan is written in JAX, so the result of the whole loan can be
traced back to each decision. This is the idea behind deep hedging, used here for a loan.

Both are steps of the pipeline. Run: python -m engine.pipeline
"""

import jax
import jax.numpy as jnp
import numpy as np

from engine.forecast import HISTORY_DAYS, MONTH, WEEK, EarningPattern
from engine.lending import CONTRACT, DEBIT_DAY, LOAN_DAYS, NOTICE_DAY, monthly_lows
from engine.neural_loan import (WEIGHTS, choose_share, describe_week, describe_worker,
                                keep_within_limits, write_weights)
from engine.settings import LoanModel
from engine.workers import WorkerGroup

LAYERS = (64, 64)
REPORTS = 60  # Points in the learning curve


def live_through_loan(weights, data, max_share):
    """Play every day of the loan. Returns what is owed and how often money ran short.

    A real debit is paid in full or not at all. Training needs smooth steps, so here it takes what is there.
    """
    due, living_cost = data["due"], data["living_cost"]
    pattern = EarningPattern(data["daily_income"], data["payout_gap"])

    def one_day(state, today):
        balance, remaining, new_income, announced = state
        day, income = today
        payment = jnp.where(day % WEEK == DEBIT_DAY, jnp.minimum(announced, balance), 0)
        balance, remaining = balance - payment + income, remaining - payment
        new_income = jnp.where(payment > 1, 0, new_income) + income

        low = data["lows"][:, day // WEEK]
        seen = describe_week(jnp, new_income, balance, due, remaining, LOAN_DAYS - day, pattern, low, living_cost)
        share, _ = choose_share(jnp, weights, seen)
        chosen = keep_within_limits(jnp, share, new_income, balance, remaining, living_cost, max_share, data["most"])
        announced = jnp.where(day % WEEK == NOTICE_DAY, chosen, announced)

        short = jax.nn.sigmoid((living_cost - balance) / (0.1 * living_cost))
        left = jnp.maximum(balance - living_cost, 0)
        left -= data["spend_rate"] * jnp.maximum(left - data["cushion"], 0)
        behind = jnp.maximum(remaining / due - (1 - jnp.minimum((day + 1) / LOAN_DAYS, 1)), 0)
        return (left, remaining, new_income, announced), (remaining / due, short, behind)

    start = (data["balance"], due, jnp.zeros_like(due), jnp.zeros_like(due))
    _, (owed, short, behind) = jax.lax.scan(one_day, start, (jnp.arange(data["future"].shape[1]), data["future"].T))
    return owed, short, behind


def cost(maker, data, settings: LoanModel):
    """What a good loan means, as one number to make small."""
    owed, short, behind = live_through_loan(write_weights(jnp, maker, data["worker"]), data, CONTRACT.max_share)
    return jnp.mean(settings.late_cost * owed[LOAN_DAYS - 1] + settings.unpaid_cost * owed[-1]
                    + settings.behind_cost * behind[:LOAN_DAYS].mean(0) + settings.short_cost * short.mean(0) * 10)


def new_maker(rng, worker):
    sizes = (worker.shape[1], *LAYERS)
    normal = lambda *shape: rng.normal(0, 1, shape)
    base = normal(WEIGHTS) * 0.3
    base[-1] = 0
    return {
        "mean": worker.mean(0), "spread": worker.std(0) + 1e-6,
        "layers": [(normal(a, b) / np.sqrt(a), np.zeros(b)) for a, b in zip(sizes, sizes[1:])],
        "output": normal(sizes[-1], WEIGHTS) * 0.01, "base": base,
    }


def train_maker(forecaster, workers: WorkerGroup, settings: LoanModel = LoanModel(), report=lambda step, cost: None):
    """`report` gets the average cost about 60 times during the training."""
    income = workers.income
    past, future = income[:, :HISTORY_DAYS], income[:, HISTORY_DAYS:]
    lows, count, steps, size = monthly_lows(forecaster, past, future), len(past), settings.steps, settings.batch
    rng = np.random.default_rng(0)
    pattern = EarningPattern.from_history(past)

    def batch():
        rows = rng.choice(count, size, replace=False)
        picked = workers.pick(rows).budget
        due = CONTRACT.amount_due(pattern.daily_income[rows] * MONTH * rng.uniform(0.2, 1.8, size))
        balance = picked.opening_balance * rng.uniform(0.5, 1.5, size)
        return _as_jax({
            "worker": describe_worker(past[rows], picked, balance, due), "due": due, "balance": balance,
            "living_cost": picked.living_cost, "cushion": picked.cushion, "spend_rate": picked.spend_rate,
            "daily_income": pattern.daily_income[rows], "payout_gap": pattern.payout_gap[rows],
            "most": CONTRACT.most_per_debit(due), "future": future[rows], "lows": lows[rows],
        })

    maker = _as_jax(new_maker(rng, np.asarray(batch()["worker"])))
    moments = jax.tree.map(jnp.zeros_like, maker), jax.tree.map(jnp.zeros_like, maker)

    @jax.jit
    def learn(maker, moments, data, step):
        value, slope = jax.value_and_grad(cost)(maker, data, settings)
        slope["mean"], slope["spread"] = jnp.zeros_like(slope["mean"]), jnp.zeros_like(slope["spread"])
        length = jnp.sqrt(sum(jnp.sum(item ** 2) for item in jax.tree.leaves(slope)))
        slope = jax.tree.map(lambda item: item * jnp.minimum(1, 1 / (length + 1e-9)), slope)
        first = jax.tree.map(lambda m, g: 0.9 * m + 0.1 * g, moments[0], slope)
        second = jax.tree.map(lambda m, g: 0.999 * m + 0.001 * g ** 2, moments[1], slope)
        rate = settings.learning_rate * 0.5 * (1 + jnp.cos(jnp.pi * step / steps))
        maker = jax.tree.map(
            lambda p, m, v: p - rate * (m / (1 - 0.9 ** (step + 1))) / (jnp.sqrt(v / (1 - 0.999 ** (step + 1))) + 1e-8),
            maker, first, second)
        return maker, (first, second), value

    recent, every = [], max(steps // REPORTS, 1)
    for step in range(steps):
        maker, moments, value = learn(maker, moments, batch(), step)
        recent.append(value)
        if (step + 1) % every == 0 or step + 1 == steps:
            report(step + 1, float(jnp.mean(jnp.array(recent))))
            recent = []
    return jax.tree.map(lambda item: np.asarray(item, dtype=np.float64), maker)


def _as_jax(tree):
    return jax.tree.map(lambda item: jnp.asarray(item, dtype=jnp.float32), tree)

