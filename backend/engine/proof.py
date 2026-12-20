"""Test a model version on workers that were never used for training or tuning."""

import os

import numpy as np
from joblib import Parallel, delayed

from engine.forecast import HISTORY_DAYS, MONTH, WEEK, EarningPattern
from engine.lending import (CONTRACT, LOAN_DAYS, LoanDesigner, choose_debit, create_neural_loan, debit_plan,
                            fill_history, monthly_lows, simulate_loan)
from engine.registry import Models
from engine.workers import WORK_TYPES, Budget, WorkerGroup

REPAID_GOAL = 0.95  # Share of safe loans that must be repaid in real life
PASS_MARKS = (0.95, 0.965, 0.975, 0.985)
NEW_USER_DAYS = (60, 90)  # How much history a new user brings
BANK_FAILURES = 0.10  # A tough guess: one debit in ten fails at the bank.
FIXED_SHARE_PACE = 1.3  # Tuned to collect about as much as our engine, so the comparison is fair.
TOGETHER = 20  # People handled by one processor at a time


def choose_pass_mark(models: Models, workers: WorkerGroup, progress=lambda done: None) -> tuple[float, list[dict]]:
    """The lowest pass mark with which enough loans are really repaid. A higher one only refuses more people."""
    tried = lend_safely(models, workers, marks=PASS_MARKS, progress=progress)
    rows = [{"pass_mark": mark, "given_credit": float((lent["loan"] > 0).mean()), **_repaid(lent)}
            for mark, lent in zip(PASS_MARKS, tried)]
    return next((row["pass_mark"] for row in rows if row["repaid"] >= REPAID_GOAL), PASS_MARKS[-1]), rows


def run_test(models: Models, workers: WorkerGroup, new_users: WorkerGroup, progress=lambda done: None) -> dict:
    """Everything the portal's proof page shows."""
    repayment = compare_repayment(models, workers)
    lent = lend_safely(models, workers, progress=progress)[0]
    return {
        "workers": len(workers.work_type),
        "forecast": check_forecast(models.forecaster, workers),
        "repayment": repayment.summary(),
        "by_work_type": {kind.name: repayment.summary(workers.work_type == position)
                         for position, kind in enumerate(WORK_TYPES)},
        "limits": compare_limits(models, workers, lent),
        "new_users": {str(days): _new_user_result(lend_safely(models, new_users, days=days)[0]) for days in NEW_USER_DAYS},
    }


def check_forecast(forecaster, workers) -> dict:
    above_low, errors, average_errors = [], [], []
    income = workers.income
    for day in range(HISTORY_DAYS, income.shape[1] - MONTH, WEEK):
        history = income[:, :day]
        actual = income[:, day:day + MONTH].sum(axis=1)
        predicted = forecaster.next_month(history)
        above_low.append(actual >= predicted["low"])
        errors.append(np.abs(actual - predicted["middle"]))
        average_errors.append(np.abs(actual - history[:, -3 * MONTH:].mean(axis=1) * MONTH))
    return {
        "low_estimate_held": float(np.mean(above_low)),
        "low_estimate_held_by_work_type": {
            work_type.name: float(np.mean(np.array(above_low)[:, workers.work_type == position]))
            for position, work_type in enumerate(WORK_TYPES)
        },
        "error_rupees": float(np.mean(errors)),
        "simple_average_error_rupees": float(np.mean(average_errors)),
    }


class RepaymentResults:
    """Results for every worker and method, which can be summed up for any group of workers."""

    def __init__(self, due):
        self._due = due
        self._methods = {}

    def add(self, method, paid, extra_short_days, failed, tried):
        month_ends = np.arange(MONTH, LOAN_DAYS + 1, MONTH)
        scheduled = self._due[:, None] * month_ends / month_ends[-1]
        # One week of grace, because debits run weekly and an EMI is due just after the month ends.
        behind = paid[:, month_ends - 1 + WEEK] < scheduled * 0.99
        self._methods[method] = (behind.mean(axis=1), paid[:, LOAN_DAYS - 1], extra_short_days, failed, tried)

    def summary(self, group=slice(None)) -> dict:
        return {
            method: {
                "months_behind": float(behind[group].mean()),
                "collected_on_time": float(collected[group].sum() / self._due[group].sum()),
                "extra_short_days": float(short_days[group].mean()),
                "failed_debits": float(failed[group].sum() / tried[group].sum()),
            }
            for method, (behind, collected, short_days, failed, tried) in self._methods.items()
        }


def compare_repayment(models: Models, workers: WorkerGroup) -> RepaymentResults:
    """Same worker, same loan of half a month's income, five ways to repay. The last one adds bank failures."""
    past, future, pattern = _split_history(workers)
    due = CONTRACT.amount_due(pattern.daily_income * MONTH / 2)
    lows = monthly_lows(models.forecaster, past, future)
    budget = workers.budget
    ai = create_neural_loan(models.maker, past, budget, budget.opening_balance, due)
    results = RepaymentResults(due)
    neural_plan = debit_plan(ai.choose_debit, due, pattern, lows, budget.living_cost)
    for method, plan, bank_failures in (
        ("fixed_emi", fixed_emi_plan(due), 0),
        ("fixed_share", fixed_share_plan(due, pattern), 0),
        ("simple_rule", debit_plan(choose_debit, due, pattern, lows, budget.living_cost), 0),
        ("neural_loan", neural_plan, 0),
        ("neural_loan_bad_bank", neural_plan, BANK_FAILURES),
    ):
        results.add(method, *_run(budget, future, due, plan, bank_failures))
    return results


def lend_safely(models: Models, workers: WorkerGroup, days=HISTORY_DAYS, marks=None, progress=lambda done: None) -> list[dict]:
    """Show the engine the latest `days` of each past, lend what it offers, and see what really happens.

    Returns one result for each pass mark, with one value for each person.
    """
    marks = marks or (models.pass_mark,)
    count = len(workers.work_type)
    groups = [workers.pick(slice(start, start + TOGETHER)) for start in range(0, count, TOGETHER)]
    processors = max((os.cpu_count() or 2) - 2, 1)  # Leave some for the person using this computer.
    parts = []
    for part in Parallel(n_jobs=processors, return_as="generator")(
            delayed(_lend_to_group)(models, group, days, marks) for group in groups):
        parts.append(part)
        progress(len(parts) / len(groups))
    everyone = np.concatenate(parts)  # people x marks x values
    names = ("loan", "promised", "own_ai", "repaid", "extra_short_days")
    return [{name: everyone[:, mark, i] for i, name in enumerate(names)} for mark in range(len(marks))]


def _lend_to_group(models, workers, days, marks) -> np.ndarray:
    past, future, _ = _split_history(workers)
    results = np.zeros((len(past), len(marks), 5))
    for person, history in enumerate(past[:, -days:]):
        budget, what_came = workers.pick(slice(person, person + 1)).budget, future[person:person + 1]
        own_budget = Budget(*(float(value[0]) for value in (budget.living_cost, budget.cushion_days, budget.spend_rate)))
        designer = LoanDesigner(models, history, own_budget, own_budget.opening_balance)
        lows = None
        for position, mark in enumerate(marks):
            strict = designer.with_pass_mark(mark)
            loan = strict.safe_limit()
            if not loan:
                continue
            design, due = strict.design(loan), CONTRACT.amount_due(loan)
            if lows is None:
                lows = monthly_lows(models.forecaster, fill_history(history)[0][None], what_came)
            plan = debit_plan(design.choose, due, designer.pattern, lows, own_budget.living_cost)
            paid, short_days, *_ = _run(budget, what_came, due, plan)
            results[person, position] = (loan, design.repay_chance, design.ai is not None, paid[0, -1] >= due, short_days[0])
    return results


def compare_limits(models: Models, workers: WorkerGroup, lent: dict) -> dict:
    """Same total money lent: our personal safe limit against a plain multiple of income."""
    past, future, pattern = _split_history(workers)
    budget, income = workers.budget, pattern.daily_income
    tight = np.argsort((income - budget.living_cost) / income)[:len(past) // 4]

    loans = income * lent["loan"].sum() / income.sum()
    due = np.maximum(CONTRACT.amount_due(loans), 1)
    ai = create_neural_loan(models.maker, past, budget, budget.opening_balance, due)
    plan = debit_plan(ai.choose_debit, due, pattern, monthly_lows(models.forecaster, past, future), budget.living_cost)
    paid, short_days, *_ = _run(budget, future, due, plan)
    by_income = {"loan": loans, "repaid": paid[:, -1] >= due, "extra_short_days": short_days}

    def summary(result):
        tight_budget = {name: values[tight] for name, values in result.items()}
        return {
            "given_credit": float((result["loan"] > 0).mean()), **_repaid(result),
            "extra_short_days": float(result["extra_short_days"].mean()),
            "tight_budget_repaid": _repaid(tight_budget)["repaid"],
            "by_work_type": {
                kind.name: {"given_credit": float((group["loan"] > 0).mean()), **_repaid(group)}
                for position, kind in enumerate(WORK_TYPES)
                for group in [{name: values[workers.work_type == position] for name, values in result.items()}]},
        }

    given = lent["loan"] > 0
    return {"promised_repaid": _average(lent["promised"][given]), "used_own_ai": _average(lent["own_ai"][given]),
            "safe_limit": summary(lent), "income_rule": summary(by_income)}


def _new_user_result(lent) -> dict:
    return {"given_credit": float((lent["loan"] > 0).mean()), **_repaid(lent)}


def _repaid(lent) -> dict:
    given = lent["loan"] > 0
    return {"repaid": _average(lent["repaid"][given]), "average_loan": _average(lent["loan"][given])}


def _average(values) -> float:
    return float(np.mean(values)) if len(values) else 0.0


def fixed_emi_plan(due):
    """One instalment a month. A missed one is tried again every week, one instalment at a time."""
    instalment = due / (LOAN_DAYS // MONTH)

    def decide(day, income, balance, remaining):
        scheduled = np.minimum(instalment * ((day + 2) // MONTH), due)
        return np.clip(scheduled - (due - remaining), 0, instalment)
    return decide


def fixed_share_plan(due, pattern: EarningPattern):
    """The same share of every week's income, with no model and no protection."""
    share = np.minimum(due / (LOAN_DAYS * pattern.daily_income) * FIXED_SHARE_PACE, CONTRACT.max_share)
    return lambda day, income, balance, remaining: np.floor(np.minimum(income * share, remaining))


def _split_history(workers):
    past, future = workers.income[:, :HISTORY_DAYS], workers.income[:, HISTORY_DAYS:]
    return past, future, EarningPattern.from_history(past)


def _run(budget, future, due, plan, bank_failures=0):
    """Returns money repaid by day, the days short of living money caused by the loan, and the debits."""
    loan = simulate_loan(future, due, budget, budget.opening_balance, plan, bank_failures)
    nothing = simulate_loan(future, due, budget, budget.opening_balance,
                            lambda day, income, balance, remaining: np.zeros_like(income))
    return loan["paid_by_day"], loan["short_days"] - nothing["short_days"], loan["failed"], loan["tried"]
