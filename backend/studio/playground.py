"""Try a trained version: on one test person, or on a file of real incomes."""

import csv
import io
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache

import numpy as np

from engine.datasets import DATASETS, Dataset
from engine.forecast import HISTORY_DAYS, MONTH, WEEK
from engine.lending import LoanDesigner
from engine.registry import Models
from engine.settings import FULL, Settings
from engine.workers import WORK_TYPES, Budget

PEOPLE_PER_TYPE = FULL.data.test_people // len(WORK_TYPES)
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y")
MOST_PEOPLE, MOST_DAYS = 500, 1_100


@lru_cache(maxsize=1)
def _test_people():
    """Always the standard test people, so that two versions can be compared on the same person."""
    return DATASETS["final_test"].make(FULL)


def try_person(models: Models, work_type, number, amount, income_change, living_cost_change, history_days) -> dict:
    row = work_type + len(WORK_TYPES) * (number - 1)
    person = _test_people().pick(slice(row, row + 1))
    history = person.income[0, HISTORY_DAYS - history_days:HISTORY_DAYS] * (1 + income_change)
    budget = Budget(float(person.budget.living_cost[0]) * (1 + living_cost_change),
                    float(person.budget.cushion_days[0]), float(person.budget.spend_rate[0]))
    designer = LoanDesigner(models, history, budget, budget.opening_balance)
    return {
        "version": models.version, "month": round(history.mean() * MONTH), "living_cost": round(budget.living_cost * MONTH),
        "next_month": {name: round(float(value[0])) for name, value in designer.next_month.items()},
        "safe_limit": designer.safe_limit(), **designer.describe(designer.design(amount), amount),
    }


def as_csv(dataset: Dataset, settings: Settings):
    """Lines of the file, one person at a time."""
    workers = dataset.make(settings)
    income, budget = workers.income.astype(int), workers.budget
    yield ",".join(["person", "work_type", "living_cost_a_day", *(f"day_{day + 1}" for day in range(income.shape[1]))]) + "\n"
    for row, days in enumerate(income):
        yield f"{row + 1},{WORK_TYPES[workers.work_type[row]].name},{budget.living_cost[row]:.0f}," + ",".join(map(str, days)) + "\n"


def check_file(models: Models, file: bytes) -> dict:
    """How good is the income forecast on these people? Needs columns person, date and amount."""
    people = _read_people(file)
    histories, actual = [], []
    for income in people.values():
        for day in range(HISTORY_DAYS, len(income) - MONTH + 1, WEEK):
            histories.append(income[day - HISTORY_DAYS:day])
            actual.append(income[day:day + MONTH].sum())
    if not histories:
        raise ValueError(f"Nobody has {HISTORY_DAYS + MONTH} days of income, which is the least this test needs")
    histories, actual = np.array(histories), np.array(actual)
    predicted = models.forecaster.next_month(histories)
    return {
        "people": len(people), "months_tested": len(actual),
        "low_estimate_held": float((actual >= predicted["low"]).mean()),
        "error_rupees": float(np.abs(actual - predicted["middle"]).mean()),
        "simple_average_error_rupees": float(np.abs(actual - histories[:, -3 * MONTH:].mean(axis=1) * MONTH).mean()),
        "average_month": float(actual.mean()),
    }


def _read_people(file: bytes) -> dict[str, np.ndarray]:
    """Daily income of each person. Days without a row count as ₹0."""
    try:
        table = csv.DictReader(io.StringIO(file.decode("utf-8-sig")))
        names = {name.strip().lower(): name for name in table.fieldnames or []}
        rows = list(table)
    except (UnicodeDecodeError, csv.Error) as error:
        raise ValueError("This is not a CSV file") from error
    if missing := [name for name in ("person", "date", "amount") if name not in names]:
        raise ValueError(f"Missing column: {', '.join(missing)}")

    paid = defaultdict(lambda: defaultdict(float))
    for line, row in enumerate(rows, 2):
        try:
            amount = float((row[names["amount"]] or "").replace(",", "").replace("₹", ""))
            when = _read_date(row[names["date"]] or "")
        except ValueError as error:
            raise ValueError(f"Line {line}: the date or amount cannot be read") from error
        if not 0 <= amount < 1e8:
            raise ValueError(f"Line {line}: the amount must be income, from 0 up")
        paid[row[names["person"]]][when] += amount
    if len(paid) > MOST_PEOPLE:
        raise ValueError(f"At most {MOST_PEOPLE} people in one file")

    people = {}
    for person, days in paid.items():
        first, count = min(days), (max(days) - min(days)).days + 1
        if count > MOST_DAYS:
            raise ValueError(f"{person} has more than {MOST_DAYS} days between the first and last payment")
        people[person] = np.array([days.get(first + timedelta(days=day), 0.0) for day in range(count)])
    return people


def _read_date(text: str) -> date:
    for form in DATE_FORMATS:
        try:
            return datetime.strptime(text.strip(), form).date()
        except ValueError:
            continue
    raise ValueError(text)
