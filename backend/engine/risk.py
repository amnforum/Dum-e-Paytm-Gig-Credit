"""Credit risk of one borrower, in the terms a lender's credit team uses. Only the admin sees this.

The chance of default and the expected loss come from the loan's own test in possible futures, so they need no extra
model. The benchmarks are our policy for the prototype. A lender would set its own.
"""

import numpy as np

from engine.forecast import MONTH

GRADES = (("A", "Low risk", 0.5), ("B", "Moderate risk", 1), ("C", "Elevated risk", 3))  # Up to this many times the policy
HIGHEST = ("D", "High risk")
# Days past due, as the Reserve Bank of India groups them
STATUSES = ((0, "Standard"), (30, "SMA-0"), (60, "SMA-1"), (90, "SMA-2"))
OVERDUE = "NPA"

MIN_HISTORY = 90  # Days
MAX_VARIATION = 0.35  # Of monthly income
MAX_ONE_SOURCE = 0.80  # Share of income from the largest payer
MIN_COVER = 1.0  # Expected income against essential expenses and other loans
MAX_REPAYMENT = 0.40  # Share of expected income that goes to all loans
MIN_PAID = 0.90  # Share of requested weeks that were paid


def grade(default_chance: float, policy: float) -> dict:
    letter, label = next(((letter, label) for letter, label, times in GRADES if default_chance <= times * policy + 1e-9), HIGHEST)
    return {"grade": letter, "label": label}


def account_status(days_past_due: int) -> str:
    return next((name for most, name in STATUSES if days_past_due <= most), OVERDUE)


def measure(unpaid: np.ndarray, pass_mark: float) -> dict:
    """`unpaid` is the money still owed at the end of each possible future."""
    default_chance, policy = float((unpaid > 0.5).mean()), 1 - pass_mark
    return grade(default_chance, policy) | {
        "default_chance": default_chance, "policy": policy, "within_policy": default_chance <= policy + 1e-9,
        "expected_loss": round(float(unpaid.mean()))}


def risk_factors(daily_income: np.ndarray, by_source: dict, expected_month: float, essential_month: float, other_loans: float,
                 repayment_month: float, weeks_paid: int, weeks_asked: int, bank_confirmed: bool) -> list[dict]:
    """Why the risk is what it is: each fact, our benchmark, and whether it is a strength."""
    months = daily_income[len(daily_income) % MONTH:].reshape(-1, MONTH).sum(axis=1)
    variation = float(months.std() / max(months.mean(), 1)) if len(months) > 1 else 1.0
    largest = max(by_source.values(), default=0) / max(sum(by_source.values()), 1)
    cover = expected_month / max(essential_month + other_loans, 1)
    repayment = (repayment_month + other_loans) / max(expected_month, 1)
    factors = [
        ("Payment history", f"{len(daily_income)} days", f"At least {MIN_HISTORY} days", len(daily_income) >= MIN_HISTORY),
        ("Income verification", "Bank confirmed" if bank_confirmed else "Uploaded file", "Bank confirmed", bank_confirmed),
        ("Month-to-month variation", f"{variation:.0%}", f"Up to {MAX_VARIATION:.0%}", variation <= MAX_VARIATION),
        ("Largest income source", f"{largest:.0%} of income", f"Up to {MAX_ONE_SOURCE:.0%}", largest <= MAX_ONE_SOURCE),
        ("Income against expenses", f"{cover:.1f} times", f"At least {MIN_COVER:.1f} times", cover >= MIN_COVER),
        ("Repayment to income", f"{repayment:.0%}", f"Up to {MAX_REPAYMENT:.0%}", repayment <= MAX_REPAYMENT),
    ]
    if weeks_asked:
        factors.append(("Repayment record", f"{weeks_paid} of {weeks_asked} weeks", f"At least {MIN_PAID:.0%}",
                        weeks_paid / weeks_asked >= MIN_PAID))
    return [{"name": name, "value": value, "benchmark": benchmark, "is_strength": bool(good)}
            for name, value, benchmark, good in factors]
