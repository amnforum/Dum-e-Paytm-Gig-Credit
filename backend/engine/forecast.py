"""Income forecasting: what will this worker probably earn, and how bad could it get?

Two models work together:
1. A trained model predicts the next 30 days of income as a low and a middle value.
   The low value is then corrected on workers the model has never seen (conformal calibration).
2. A twin finder looks up workers with a similar past and uses what really happened to
   them next. This gives hundreds of possible futures that include real bad months.
"""

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from engine.settings import IncomeModel

HISTORY_DAYS = 180
MONTH = 30
WEEK = 7
QUANTILES = {"low": 0.10, "middle": 0.50}


@dataclass
class EarningPattern:
    """How much a worker earns and how often the money arrives."""

    daily_income: float | np.ndarray
    payout_gap: float | np.ndarray  # Average days between payouts

    @classmethod
    def from_history(cls, history: np.ndarray) -> "EarningPattern":
        history = np.asarray(history, dtype=float)[..., -HISTORY_DAYS:]
        payout_days = np.maximum((history > 0).sum(axis=-1), 1)
        return cls(np.maximum(history.mean(axis=-1), 50.0), history.shape[-1] / payout_days)

    @property
    def usual_income(self):
        """What usually comes in between two debits, or on one payday if paydays are rarer than debits."""
        return self.daily_income * np.maximum(self.payout_gap, WEEK)


def describe_history(history: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Turn each income history (rows) into model inputs and its typical daily income."""
    history = np.atleast_2d(history)[:, -HISTORY_DAYS:].astype(float)
    pattern = EarningPattern.from_history(history)
    scaled = history / pattern.daily_income[:, None]
    months = scaled.reshape(len(scaled), -1, MONTH).mean(axis=2)
    paid = scaled > 0
    days_since_payout = np.where(paid.any(axis=1), paid[:, ::-1].argmax(axis=1), HISTORY_DAYS)
    inputs = np.column_stack([
        *(scaled[:, -days:].mean(axis=1) for days in (3, WEEK, 2 * WEEK, 2 * MONTH, 3 * MONTH)),
        months, months.std(axis=1), months.min(axis=1), months[:, -2:].mean(axis=1) - months[:, :2].mean(axis=1),
        np.log(pattern.payout_gap), days_since_payout / pattern.payout_gap, days_since_payout / MONTH,
        np.log1p(scaled.max(axis=1)), scaled.std(axis=1) / np.sqrt(pattern.payout_gap),
        paid[:, -MONTH:].mean(axis=1) * pattern.payout_gap,
    ])
    return inputs, pattern.daily_income


class IncomeForecaster:
    def fit(self, training_income: np.ndarray, calibration_income: np.ndarray,
            settings: IncomeModel = IncomeModel()) -> "IncomeForecaster":
        inputs, targets = self._monthly_examples(training_income)
        self.models = {
            name: HistGradientBoostingRegressor(
                loss="quantile", quantile=level, max_iter=settings.trees, learning_rate=settings.learning_rate,
                max_leaf_nodes=settings.leaves, min_samples_leaf=60, random_state=0,
            ).fit(inputs, targets)
            for name, level in QUANTILES.items()
        }
        self._calibrate(calibration_income)
        self._learn_twins(training_income)
        return self

    def next_month(self, history: np.ndarray) -> dict[str, np.ndarray]:
        """Predict total income for the next 30 days."""
        inputs, typical = describe_history(history)
        low = np.maximum(self.models["low"].predict(inputs) - self.low_margin, 0)
        middle = np.maximum(self.models["middle"].predict(inputs), low)
        return {"low": low * typical * MONTH, "middle": middle * typical * MONTH}

    def possible_futures(self, history: np.ndarray, days: int, count: int = 400) -> np.ndarray:
        """Income paths of the workers whose past looked most like this one."""
        inputs, typical = describe_history(history)
        _, nearest = self.twin_index.kneighbors(self.twin_scaler.transform(inputs), n_neighbors=count)
        return self.twin_futures[nearest[0], :days] * typical[0]

    def _monthly_examples(self, income):
        inputs, targets = [], []
        for day in range(HISTORY_DAYS, income.shape[1] - MONTH, 2 * WEEK):
            features, typical = describe_history(income[:, :day])
            inputs.append(features)
            targets.append(income[:, day:day + MONTH].mean(axis=1) / typical)
        return np.vstack(inputs), np.concatenate(targets)

    def _calibrate(self, income):
        inputs, targets = self._monthly_examples(income)
        self.low_margin = np.quantile(self.models["low"].predict(inputs) - targets, 0.90)

    def _learn_twins(self, income):
        longest_loan = income.shape[1] - HISTORY_DAYS
        inputs, typical = describe_history(income[:, :HISTORY_DAYS])
        self.twin_futures = (income[:, -longest_loan:] / typical[:, None]).astype(np.float32)
        self.twin_scaler = StandardScaler().fit(inputs)
        self.twin_index = NearestNeighbors().fit(self.twin_scaler.transform(inputs))
