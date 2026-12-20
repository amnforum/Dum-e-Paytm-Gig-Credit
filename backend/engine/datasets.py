"""The datasets of one training run: how each is made, what is in it, and whether it can be trusted.

A dataset is fully described by the settings and its seed, so it can be made again at any time, exactly the same.
"""

import hashlib
from dataclasses import dataclass

import numpy as np

from engine.forecast import HISTORY_DAYS, MONTH
from engine.lending import CONTRACT, LOAN_DAYS
from engine.settings import Settings
from engine.workers import WORK_TYPES, WorkerGroup, compare_with_published, create_workers

TOTAL_DAYS = HISTORY_DAYS + LOAN_DAYS + CONTRACT.extra_days
MOST_FROM_PUBLISHED = 0.25  # A figure may be this far from the published one.
INCOME_BAR, TOP_BAR = 10_000, 100_000  # Rupees a month, for the bar chart
SAMPLES_PER_TYPE = 3


@dataclass(frozen=True)
class Dataset:
    id: str
    name: str
    used_for: str
    seed: int
    for_training: bool = False

    def people(self, settings: Settings) -> int:
        data = settings.data
        return {"income_training": data.income_people, "income_margin": 1_200, "practice_loans": data.practice_people,
                "pass_mark": data.pass_mark_people, "final_test": data.test_people,
                "new_users": data.test_people * 3 // 10}[self.id]

    def make(self, settings: Settings) -> WorkerGroup:
        seed = self.seed + 10_000 * settings.data.draw * self.for_training
        return create_workers(self.people(settings), TOTAL_DAYS, seed, settings.world)


DATASETS = {item.id: item for item in (
    Dataset("income_training", "Income training", "The income model learns from these people. They are also the possible futures", 1, True),
    Dataset("income_margin", "Income safety margin", "Corrects the low estimate on people the income model has not seen", 2, True),
    Dataset("practice_loans", "Practice loans", "The loan model learns by giving loans to these people", 3, True),
    Dataset("pass_mark", "Pass mark", "Finds how strict the safety test must be", 777),
    Dataset("final_test", "Final test", "Never used for training. The same people test every version", 2026),
    Dataset("new_users", "New users", "Tests people who bring only 60 or 90 days of history", 2027),
)}


def describe(dataset: Dataset, workers: WorkerGroup, settings: Settings) -> dict:
    """What the Model Studio shows about one dataset."""
    income = workers.income
    months = income.mean(axis=1) * MONTH
    bars = np.minimum(months // INCOME_BAR, TOP_BAR // INCOME_BAR).astype(int)
    return {
        "id": dataset.id, "name": dataset.name, "used_for": dataset.used_for, "for_training": dataset.for_training,
        "people": len(income), "days": income.shape[1], "rows": int(income.size), "seed": dataset.seed,
        "fingerprint": hashlib.sha256(income.astype(np.int64).tobytes()).hexdigest()[:12],
        "income_bars": [{"from": int(i * INCOME_BAR), "people": int((bars == i).sum())}
                        for i in range(TOP_BAR // INCOME_BAR + 1)],
        "by_work_type": [
            {"name": kind.name, "people": int(group.sum()), "middle_month": round(float(np.median(months[group]))),
             "paid_days": round(float((income[group] > 0).sum(axis=1).mean() / income.shape[1] * MONTH), 1),
             "living_cost": round(float(np.median(workers.budget.living_cost[group]) * MONTH)),
             "paid_by": [source.name for source in kind.sources]}
            for position, kind in enumerate(WORK_TYPES) for group in [workers.work_type == position]],
        "samples": [
            {"person": int(row) + 1, "work_type": WORK_TYPES[workers.work_type[row]].name, "month": round(float(months[row])),
             "living_cost": round(float(workers.budget.living_cost[row] * MONTH)), "daily_income": income[row].astype(int).tolist()}
            for row in range(min(SAMPLES_PER_TYPE * len(WORK_TYPES), len(income)))],
    }


def check(groups: dict[str, WorkerGroup], settings: Settings) -> dict:
    """Checks that must hold before training. `published` may fail when the user tries another world on purpose."""
    published = compare_with_published(settings.world)
    people = {name: {row.tobytes() for row in group.income} for name, group in groups.items()}
    names = list(people)
    shared = sum(len(people[a] & people[b]) for i, a in enumerate(names) for b in names[i + 1:])
    income = [group.income for group in groups.values()]
    far = [row["name"] for row in published if abs(row["ours"] / row["published"] - 1) > MOST_FROM_PUBLISHED]
    return {
        "published": published,
        "checks": [
            {"id": "clean", "name": "No missing or negative amounts",
             "passed": all(bool(np.isfinite(item).all() and (item >= 0).all()) for item in income)},
            {"id": "separate", "name": "Nobody is in two datasets", "passed": shared == 0},
            {"id": "everyone", "name": "Everyone has some income",
             "passed": all(bool((item.sum(axis=1) > 0).all()) for item in income)},
            {"id": "published", "name": f"Within {MOST_FROM_PUBLISHED:.0%} of every published figure", "passed": not far,
             "note": f"Too far: {', '.join(far)}" if far else ""},
        ],
    }
