"""What happens when a weekly debit does not go through, from a reminder to the lender taking over.

The engine already asks for ₹0 when there is no spare money, and those weeks never count against the worker.
So a missed week here means that money was there, or that we can no longer see it.
"""

CALL_AFTER = 4  # Missed weeks in a row
LENDER_AFTER = 13  # About 90 days, when Indian lenders must treat a loan as overdue
INCOME_MISSING_DAYS = 14
INCOME_MISSING_GAPS = 3
FREE_SKIPS = 2  # Weeks the worker may skip in one loan, no questions asked

STEPS = {
    "on_track": "On track",
    "reminder": "Reminder sent. The next amount is worked out again from the new balance.",
    "pay_link": "AutoPay is off. A pay link with the same weekly amount is sent instead.",
    "income_missing": "No recent work income seen. The borrower is asked to connect the account they are paid in now.",
    "call": "Relationship call to agree a revised plan. New credit is paused until payments restart.",
    "lender": "Handed to the lender. The loss guarantee, if agreed, applies from now.",
}


def next_step(missed_weeks: int, autopay_on: bool, days_without_income: int, payout_gap: float, is_overdue: bool) -> str:
    if missed_weeks >= LENDER_AFTER or is_overdue:
        return "lender"
    if missed_weeks >= CALL_AFTER:
        return "call"
    if days_without_income > max(INCOME_MISSING_DAYS, INCOME_MISSING_GAPS * payout_gap):
        return "income_missing"
    if not autopay_on:
        return "pay_link"
    return "reminder" if missed_weeks else "on_track"
