"""The Neural Loan: one small AI per worker that decides how much the weekly AutoPay takes.

A larger network (the maker) reads a worker's history and writes the weights of a tiny
network made only for that worker and loan. No training is needed when a loan is created.
The maker was trained in train.py. This file only uses it, with plain NumPy.
"""

import time
from dataclasses import dataclass

import numpy as np

from engine.forecast import MONTH, WEEK, EarningPattern, describe_history
from engine.workers import Budget

LOAN_DAYS = 26 * WEEK
KEPT_DAYS = 2
SIGNALS = ("New income", "Account balance", "Days money lasts", "Pace needed", "Ahead or behind", "Next month", "Left to repay")
INPUTS = len(SIGNALS)
HIDDEN = 8
WEIGHTS = INPUTS * HIDDEN + HIDDEN + HIDDEN + 1  # Size of each worker's own network


def describe_worker(history, budget: Budget, balance, due):
    """What the maker reads about each worker (rows)."""
    inputs, daily_income = describe_history(history)
    columns = [budget.living_cost / daily_income, np.log(budget.cushion_days), budget.spend_rate * 10,
               balance / budget.cushion, due / (daily_income * MONTH)]
    return np.column_stack([inputs, *(np.broadcast_to(column, daily_income.shape) for column in columns)])


def describe_week(xp, income, balance, due, remaining, days_left, pattern: EarningPattern, monthly_low, living_cost):
    """What the worker's own network sees before each weekly debit. `xp` is NumPy or JAX.

    `income` is what has come in since the last debit that went through. It is already part of `balance`.
    """
    days_to_cover = xp.maximum(pattern.payout_gap, 3)
    schedule = due * xp.clip(days_left / LOAN_DAYS, 0, 1)
    parts = [
        xp.log1p(income / (pattern.daily_income * xp.maximum(pattern.payout_gap, WEEK))),
        xp.minimum(balance / (living_cost * days_to_cover), 5),
        xp.log1p(balance / (living_cost * WEEK)),
        xp.minimum(remaining / xp.maximum(days_left, WEEK) / pattern.daily_income, 1) * 4,
        (remaining - schedule) / due * 4,
        xp.minimum(monthly_low / (living_cost * MONTH), 3),
        remaining / due,
    ]
    return xp.stack(xp.broadcast_arrays(*parts), axis=-1)


def choose_share(xp, weights, seen):
    """Run a worker's own network. Returns a number from 0 to 1, and the hidden layer behind it."""
    first = weights[..., :INPUTS * HIDDEN].reshape(*weights.shape[:-1], HIDDEN, INPUTS)
    first_bias, second, last_bias = (weights[..., -2 * HIDDEN - 1:-HIDDEN - 1], weights[..., -HIDDEN - 1:-1],
                                     weights[..., -1])
    hidden = xp.tanh((first @ seen[..., None])[..., 0] + first_bias)
    return 1 / (1 + xp.exp(-xp.clip((hidden * second).sum(-1) + last_bias, -30, 30))), hidden


def keep_within_limits(xp, share, income, balance, remaining, living_cost, max_share, most):
    """Last layer of every network. It cannot cross the agreed limits, whatever it has learned.

    Two days of living money stay untouched: the day of the notice and the day of the debit.
    """
    spare_cash = xp.maximum(balance - KEPT_DAYS * living_cost, 0)
    return xp.minimum(xp.minimum(xp.minimum(income * share * max_share, most), spare_cash), remaining)


def write_weights(xp, maker, worker):
    """The maker writes one set of weights for each worker."""
    layer = xp.clip((worker - maker["mean"]) / maker["spread"], -4, 4)
    for matrix, bias in maker["layers"]:
        layer = xp.tanh(layer @ matrix + bias)
    return maker["base"] + layer @ maker["output"]


@dataclass
class NeuralLoan:
    """A worker's own network, together with the limits it must respect."""

    weights: np.ndarray
    max_share: float

    def choose_debit(self, income, balance, due, remaining, days_left, pattern, monthly_low, living_cost, most):
        seen = describe_week(np, income, balance, due, remaining, days_left, pattern, monthly_low, living_cost)
        share, _ = choose_share(np, self.weights, seen)
        return np.floor(keep_within_limits(np, share, income, balance, remaining, living_cost, self.max_share, most))

    def show_thinking(self, *facts) -> dict:
        """What the network saw and how strongly each part reacted, for drawing it. Takes the same facts."""
        started = time.perf_counter()
        seen = describe_week(np, *facts[:-1])
        share, hidden = choose_share(np, self.weights, seen)
        return {"milliseconds": (time.perf_counter() - started) * 1000, "signals": seen.tolist(),
                "hidden": hidden.tolist(), "share": float(share) * self.max_share}

    def drawing(self) -> dict:
        """The real connections of this network."""
        return {"signals": SIGNALS, "first": self.weights[:INPUTS * HIDDEN].reshape(HIDDEN, INPUTS).round(3).tolist(),
                "second": self.weights[-HIDDEN - 1:-1].round(3).tolist()}
