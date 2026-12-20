"""Stand-ins for outside parties: the lender, and the passing of time for dummy accounts.

Each can be replaced by a partner's real API without changing the engine.
"""

from datetime import date, timedelta
from enum import Enum

import numpy as np

from engine.forecast import HISTORY_DAYS, WEEK
from engine.statement import Transaction
from engine.workers import WORK_TYPES, create_workers

LENDER_NAME = "GIG CREDIT LENDING PARTNER"
REPLAY_WEEKS = 12

SENDERS = {
    "Swiggy": "BUNDL TECHNOLOGIES PVT LTD", "Uber": "UBER INDIA SYSTEMS PVT LTD",
    "Rapido": "ROPPEN TRANSPORTATION SERVICES PVT LTD", "YouTube": "GOOGLE ASIA PACIFIC PTE LTD",
    "Instagram": "META PLATFORMS INC", "Brand deals": "BLUE KITE MEDIA PVT LTD",
}
# Where the money goes, and what share of each day's spending
SHOPS = {
    "Delivery and rides": (("INDIAN OIL PETROL PUMP", 0.35), ("SRI BALAJI KIRANA", 0.35), ("ATM CASH", 0.30)),
    "Creator": (("CITY HOME RENTALS", 0.40), ("FRESH BASKET STORES", 0.35), ("CAMERA AND LIGHTS HUB", 0.25)),
}


class LenderMode(str, Enum):
    AUTOMATIC = "automatic"
    REJECT = "reject"
    OFFLINE = "offline"


class Scenario(str, Enum):
    NORMAL = "normal"
    GOOD_WEEK = "good_week"
    BAD_WEEK = "bad_week"
    INCOME_STOPS = "income_stops"
    EMPTY_ACCOUNT = "empty_account"


INCOME_CHANGE = {Scenario.GOOD_WEEK: 1.8, Scenario.BAD_WEEK: 0.3, Scenario.INCOME_STOPS: 0.0}


class SimulatedLender:
    """Partner lender with simple written rules. It reads only the signed portfolio."""

    def __init__(self, mode: LenderMode):
        self._mode = mode

    def review(self, amount: int, portfolio: dict) -> str:
        """Returns "approved" or the reason for refusing."""
        if self._mode == LenderMode.OFFLINE:
            return "lender_offline"
        if self._mode == LenderMode.REJECT:
            return "lender_policy"
        if not portfolio["bank_confirmed"]:
            return "bank_check_needed"
        return "too_large" if amount > portfolio["safe_limit"] else "approved"


def dummy_history(work_type: str, number: int, today: date) -> list[Transaction]:
    """Six months of payments for a dummy account, made by the same generator that trained the models."""
    position = [item.name for item in WORK_TYPES].index(work_type)
    row = position + len(WORK_TYPES) * number
    group = create_workers(row + 1, HISTORY_DAYS, seed=77)
    budget = group.budget
    budget = type(budget)(budget.living_cost[row], budget.cushion_days[row], budget.spend_rate[row])
    balance, items = budget.opening_balance, []
    for day, payouts in enumerate(group.payouts[row]):
        when = today - timedelta(days=HISTORY_DAYS - 1 - day)
        for source, amount in zip(WORK_TYPES[position].sources, payouts):
            if amount:
                balance += amount
                items.append(Transaction(when, SENDERS[source.name], "PAYOUT", int(amount), round(balance)))
        left = budget.after_spending(balance)
        for shop, share in SHOPS[work_type]:
            if spent := round((balance - left) * share):
                items.append(Transaction(when, shop, "UPI PAYMENT", -spent, round(left)))
        balance = left
        if day in (32, 98, 167):
            items.append(Transaction(when, "SUNITA K", "FAMILY", 1500))
    return items


def replay_day(history: list[Transaction], today: date, scenario: Scenario) -> list[Transaction]:
    """For the demo: the same weekday from the person's own past happens again, changed by the scenario."""
    first = min(item.date for item in history)
    weeks = int(np.clip((today - first).days // WEEK, 1, REPLAY_WEEKS))
    then = today - timedelta(days=weeks * WEEK)
    change = INCOME_CHANGE.get(Scenario(scenario), 1.0)
    return [
        Transaction(today, item.party, item.note, amount)
        for item in history if item.date == then and item.party != LENDER_NAME
        if (amount := round(item.amount * change) if item.amount > 0 else item.amount)
    ]
