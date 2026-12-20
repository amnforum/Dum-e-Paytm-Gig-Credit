"""Lending rules: how much to lend, and how much the weekly AutoPay takes.

Each loan is run by its own Neural Loan. Before it is used it must pass a test in hundreds of possible
futures: repay the loan in nearly all of them, and cost the worker at most one extra tight day a month.
If it fails, the simpler `choose_debit` rule takes the same test.

The week follows the UPI AutoPay rules. The amount is fixed and announced one day before the debit. The bank then
pays all of it or none of it. After a failed debit the next amount is worked out again from the new balance.
"""

import copy
from dataclasses import dataclass, replace

import numpy as np

from engine.forecast import HISTORY_DAYS, MONTH, WEEK, EarningPattern, IncomeForecaster
from engine.neural_loan import KEPT_DAYS, LOAN_DAYS, NeuralLoan, describe_worker, write_weights
from engine.registry import Models
from engine.workers import Budget

MAX_TIGHT_DAYS = 1.0  # Extra days a month without enough living money, on average
NOTICE_DAY, DEBIT_DAY = 5, 6  # Days of each loan week, counted from 0
FULL_HISTORY = 90  # Days of payments needed before the whole safe limit is offered
SHORTEST_HISTORY = 45  # Days of payments needed before any loan is offered
STARTER_LIMIT = 5_000
EXAMPLE_WEEKS = {"Lower-income week": 0.5, "Usual week": 1, "Higher-income week": 2}

# Tuned on separate workers, never on the workers used in the proof test.
EARLY_PACE = 2.0  # Collect ahead of plan in good weeks, to leave room for bad months.
COMFORT_DAYS = 3  # Collect at full pace once this many days of living money are covered.
GAP_CAUTION = 0.06  # Share of a predicted monthly shortfall to keep back today.


@dataclass(frozen=True)
class FlexContract:
    """Limits the worker and lender agree to once, when AutoPay is approved."""

    max_share: float = 0.30  # Of the income since the last debit
    extra_days: int = 6 * WEEK
    yearly_flat_rate: float = 0.18
    max_loan: int = 75_000
    min_loan: int = 3_000
    upi_limit: int = 15_000  # UPI AutoPay needs no PIN up to this amount.
    weeks_in_one_debit: int = 6  # Lets someone who is paid once a month pay several weeks together.

    @property
    def cost_rate(self) -> float:
        return self.yearly_flat_rate * LOAN_DAYS / 365

    def amount_due(self, loan):
        return np.round(loan * (1 + self.cost_rate))

    def most_per_debit(self, due):
        """The AutoPay maximum that the worker approves with their UPI PIN."""
        usual = np.ceil(due * WEEK / LOAN_DAYS * self.weeks_in_one_debit / 100) * 100
        return np.minimum(usual, self.upi_limit)


CONTRACT = FlexContract()


def choose_debit(income, balance, due, remaining, days_left, pattern: EarningPattern, monthly_low, living_cost, most,
                 contract: FlexContract = CONTRACT):
    """The simple rule, used when a Neural Loan fails its test. Works for one worker or thousands."""
    spare_cash = balance - KEPT_DAYS * living_cost
    daily_need = np.maximum(due / LOAN_DAYS, remaining / np.maximum(days_left, WEEK))
    good_week = np.clip(income / pattern.usual_income, 0.5, 2.0)

    # Someone paid once a month must live on this money for a month, so comfort depends on the gap.
    comfort_money = living_cost * np.maximum(COMFORT_DAYS, pattern.payout_gap)
    cash_comfort = np.clip(spare_cash / comfort_money, 0, 2)
    share = np.clip(daily_need / pattern.daily_income * EARLY_PACE * good_week * cash_comfort, 0, contract.max_share)

    # Keep money back when the model expects next month's income to miss living costs.
    expected_gap = np.maximum(living_cost * MONTH - monthly_low, 0)
    spare_cash = np.maximum(spare_cash - GAP_CAUTION * expected_gap, 0)
    return np.floor(np.minimum(np.minimum(np.minimum(income * share, most), spare_cash), remaining))


def monthly_lows(forecaster: IncomeForecaster, past: np.ndarray, future: np.ndarray) -> np.ndarray:
    """Model's low estimate on every notice day, using only what was known by then. One column for each week."""
    income = np.hstack([past[:, -HISTORY_DAYS:], future])
    seen_until = range(HISTORY_DAYS + NOTICE_DAY + 1, income.shape[1] + 1, WEEK)
    return np.column_stack([forecaster.next_month(income[:, :day])["low"] for day in seen_until])


def create_neural_loan(maker, history, budget: Budget, balance, due, contract: FlexContract = CONTRACT) -> NeuralLoan:
    """Write a new network for this worker and this loan. For many workers, each row gets its own."""
    return NeuralLoan(write_weights(np, maker, describe_worker(history, budget, balance, due)), contract.max_share)


def debit_plan(choose, due, pattern, lows, living_cost, contract: FlexContract = CONTRACT):
    """`choose` is a Neural Loan's `choose_debit`, or the simple rule."""
    most = contract.most_per_debit(due)

    def decide(day, income, balance, remaining):
        return choose(income, balance, due, remaining, LOAN_DAYS - day, pattern, lows[:, day // WEEK], living_cost, most)
    return decide


def simulate_loan(income, due, budget: Budget, opening_balance, decide, bank_failures: float = 0.0):
    """Play a loan day by day. Each row of `income` is one worker or one possible future.

    Debits run in the morning, before the day's income. `bank_failures` is the share of debits that fail for no
    reason of the worker's, to test what that does to the loan.
    """
    count, days = income.shape
    balance = np.broadcast_to(np.asarray(opening_balance, dtype=float), count).copy()
    paid, announced, new_income, short_days, failed, tried = (np.zeros(count) for _ in range(6))
    paid_by_day = np.empty((count, days))
    luck = np.random.default_rng(0)
    for day in range(days):
        if day % WEEK == DEBIT_DAY:
            goes_through = (balance >= announced) & (luck.random(count) >= bank_failures) & (announced > 0)
            tried += announced > 0
            failed += (announced > 0) & ~goes_through
            balance -= announced * goes_through
            paid += announced * goes_through
            new_income[goes_through] = 0
        balance += income[:, day]
        new_income += income[:, day]
        short_days += balance < budget.living_cost
        if day % WEEK == NOTICE_DAY:
            announced = decide(day, new_income, balance, due - paid)
        balance = budget.after_spending(balance)
        paid_by_day[:, day] = paid
    return {"paid_by_day": paid_by_day, "short_days": short_days, "failed": failed, "tried": tried}


def fill_history(history: np.ndarray) -> tuple[np.ndarray, int]:
    """For a new user: repeat the days we have seen to fill 180 days. Returns the history and the days really seen.

    The repeated part is no new evidence, so `safe_limit` offers less until there is enough real history.
    """
    history = np.asarray(history, dtype=float)[-HISTORY_DAYS:]
    seen = len(history)
    return np.tile(history, HISTORY_DAYS // max(seen, 1) + 1)[-HISTORY_DAYS:] if seen else np.zeros(HISTORY_DAYS), seen


@dataclass(frozen=True)
class LoanDesign:
    ai: NeuralLoan | None  # None means the simple rule did better in the test
    repay_chance: float  # Share of futures in which the loan is fully repaid
    usual_days: float  # Days until half of the futures are repaid
    tight_days: float  # Extra days a month without enough living money, caused by the loan
    owed: np.ndarray  # Share still owed, for each future and day
    first_month: float  # Usual amount repaid in the first 30 days
    pass_mark: float  # Share of futures that must repay. Each model version has its own, set in training

    @property
    def is_safe(self) -> bool:
        return self.repay_chance >= self.pass_mark and self.tight_days <= MAX_TIGHT_DAYS

    @property
    def choose(self):
        return self.ai.choose_debit if self.ai else choose_debit


class LoanDesigner:
    """Creates and tests loans for one worker against hundreds of possible futures."""

    def __init__(self, models: Models, history, budget: Budget, balance,
                 contract: FlexContract = CONTRACT):
        """`history` is one number for each day. New users may have fewer than 180 days."""
        history, self.days_seen = fill_history(history)
        forecaster = models.forecaster
        self.contract, self.pass_mark = contract, models.pass_mark
        self._maker = models.maker
        self._tested = {}
        self._history = history
        self.budget = budget
        self.balance = balance
        self.pattern = EarningPattern.from_history(history)
        self.next_month = forecaster.next_month(history)
        self.futures = forecaster.possible_futures(history, LOAN_DAYS + contract.extra_days)
        self.covers_living_cost = self.next_month["middle"][0] >= budget.living_cost * MONTH
        self._lows = monthly_lows(forecaster, np.tile(history, (len(self.futures), 1)), self.futures)
        without_loan = simulate_loan(self.futures, 0, budget, balance, lambda *today: np.zeros(len(self.futures)))
        self._usual_short_days = without_loan["short_days"].mean()

    def with_pass_mark(self, pass_mark: float) -> "LoanDesigner":
        """The same worker with another pass mark. Tests already done are reused."""
        other = copy.copy(self)
        other.pass_mark = pass_mark
        return other

    def design(self, loan: float) -> LoanDesign:
        """Create the worker's own AI for this loan and test it."""
        own = self._tested_once(loan, own_ai=True)
        if own.is_safe:
            return own
        return max(own, self._tested_once(loan, own_ai=False), key=lambda design: (design.is_safe, design.repay_chance))

    def _tested_once(self, loan, own_ai) -> LoanDesign:
        if (loan, own_ai) not in self._tested:
            ai = self.create_ai(loan) if own_ai else None
            self._tested[loan, own_ai] = self._test(
                ai.choose_debit if ai else choose_debit, self.contract.amount_due(loan), ai)
        return replace(self._tested[loan, own_ai], pass_mark=self.pass_mark)

    def forget_tests(self) -> None:
        self._tested.clear()

    def describe(self, design: LoanDesign, loan: float) -> dict:
        """A tested loan in plain numbers, with what the first debit would take in three kinds of weeks."""
        due = self.contract.amount_due(loan)
        most = float(self.contract.most_per_debit(due))

        def example(size):
            income = float(round(self.pattern.usual_income * size))
            to_loan = design.choose(income, self.balance + income * 0.3, due, due, LOAN_DAYS, self.pattern,
                                    self.next_month["low"][0], self.budget.living_cost, most)
            return {"income": income, "to_loan": int(to_loan)}

        return {
            "repay_chance": design.repay_chance, "pass_mark": design.pass_mark, "tight_days": max(design.tight_days, 0),
            "is_safe": design.is_safe, "weeks": round(design.usual_days / WEEK) if np.isfinite(design.usual_days) else None,
            "first_month": round(design.first_month), "most_per_debit": round(most),
            "examples": [{"name": name, **example(size)} for name, size in EXAMPLE_WEEKS.items()],
        }

    def create_ai(self, loan: float) -> NeuralLoan:
        due = self.contract.amount_due(loan)
        ai = create_neural_loan(self._maker, self._history, self.budget, self.balance, due, self.contract)
        return NeuralLoan(ai.weights[0], ai.max_share)

    def _test(self, choose, due, ai) -> LoanDesign:
        plan = debit_plan(choose, due, self.pattern, self._lows, self.budget.living_cost, self.contract)
        result = simulate_loan(self.futures, due, self.budget, self.balance, plan)
        paid = result["paid_by_day"]
        repaid = paid[:, -1] >= due
        days = np.where(repaid, (paid >= due).argmax(axis=1) + 1, np.inf)
        tight_days = (result["short_days"].mean() - self._usual_short_days) * MONTH / self.futures.shape[1]
        return LoanDesign(ai, float(repaid.mean()), float(np.median(days)), float(tight_days),
                          1 - paid / due, float(np.median(paid[:, MONTH - 1])), self.pass_mark)

    def unpaid_from_today(self, choose, due, remaining, days, pattern, living_cost, most) -> np.ndarray:
        """Play a running loan on from today. Returns the money still owed at the end of each possible future."""
        days_left = LOAN_DAYS + self.contract.extra_days - days
        if days_left <= 0:
            return np.full(len(self.futures), float(remaining))

        def decide(day, income, balance, left):
            return choose(income, balance, due, left, LOAN_DAYS - days - day, pattern, self._lows[:, day // WEEK],
                          living_cost, most)
        result = simulate_loan(self.futures[:, :days_left], remaining, self.budget, self.balance, decide)
        return remaining - result["paid_by_day"][:, -1]

    def safe_limit(self, step: int = 500) -> int:
        """Largest loan that still passes the test.

        No loan is offered while the worker's expected income is below their living cost, or before
        there is enough history. New users get a small starter loan first.
        """
        if not self.covers_living_cost or self.days_seen < SHORTEST_HISTORY:
            return 0
        largest = self.contract.max_loan if self.days_seen >= FULL_HISTORY else STARTER_LIMIT
        low, high = 0, largest // step
        while low < high:
            middle = (low + high + 1) // 2
            low, high = (middle, high) if self.design(middle * step).is_safe else (low, middle - 1)
        limit = low * step
        return limit if limit >= self.contract.min_loan else 0

    def likely_monthly_income(self) -> float:
        """Income the worker beats in nine out of ten possible futures."""
        months = self.futures[:, :3 * MONTH].sum(axis=1) / 3
        return float(np.quantile(months, 0.10))
