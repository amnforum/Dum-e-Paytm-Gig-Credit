"""Closes the loop: what people and real results say about the live model, and what the next training run should change.

People never change a payment here. Their answers move one training setting by a small, limited step. The new version must
then pass the same tests as any other, and a person must sign it off.
"""

from enum import Enum

import numpy as np

from engine.forecast import MONTH
from engine.settings import LoanModel

ENOUGH_REVIEWS = 5
LARGEST_STEP = 0.3  # One round of feedback changes the setting by at most this share.
AGREE_GOAL = 0.80
LOW_HELD_GOAL = 0.90
COMPLETED_GOAL = 0.95
LARGE_SHARE = 0.20  # Amounts above this share of the income are worth a look.


class Verdict(str, Enum):
    RIGHT = "right"
    TOO_HIGH = "too_high"
    TOO_LOW = "too_low"


def why_review(income: int, amount: int, status: str) -> str | None:
    """Why a person should look at this decision. None means that it is a routine one."""
    if status in ("failed", "missed"):
        return "Payment not completed"
    if income and not amount:
        return "₹0 in a week with income"
    if income and amount / income > LARGE_SHARE:
        return f"Took more than {LARGE_SHARE:.0%}"
    return None


def suggest(verdicts: list[str], settings: dict) -> dict:
    """The change for the next run. A higher cost of low-balance days makes the AI take less, and a lower one more."""
    counts = {verdict.value: verdicts.count(verdict.value) for verdict in Verdict}
    total, now = len(verdicts), settings["loan_model"]["short_cost"]
    limits = LoanModel.model_json_schema()["properties"]["short_cost"]
    lean = (counts["too_high"] - counts["too_low"]) / total if total else 0
    new = round(float(np.clip(now * (1 + LARGEST_STEP * lean), limits["minimum"], limits["maximum"])), 2)
    return {
        "counts": counts, "total": total, "needed": ENOUGH_REVIEWS, "setting": limits["title"], "now": now, "new": new,
        "is_ready": total >= ENOUGH_REVIEWS and new != now,
        "settings": settings | {"loan_model": settings["loan_model"] | {"short_cost": new}},
    }


def check_forecasts(daily_income: np.ndarray, forecasts: list[tuple[int, int, int]]) -> list[dict]:
    """Compare past forecasts with what really came. Each is (first day in `daily_income`, low, middle)."""
    return [{"held": bool(real >= low), "error": abs(float(real) - middle)}
            for start, low, middle in forecasts if 0 <= start <= len(daily_income) - MONTH
            for real in [daily_income[start:start + MONTH].sum()]]
