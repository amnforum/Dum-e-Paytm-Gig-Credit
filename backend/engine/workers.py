"""Income histories for training, fitted to published figures about Indian gig workers.

No public dataset holds real people's daily gig income, so the histories are generated. Their averages, spread and
ups and downs are matched to the published figures below. `compare_with_published` checks the match.
"""

from dataclasses import dataclass

import numpy as np

from engine.settings import World

IDINSIGHT = ("IDinsight, platform records of delivery riders, 2024",
             "https://www.idinsight.org/wp-content/uploads/2025/02/DERII-India_-Descriptive-Study-Report.pdf")
URBAN_COMPANY = ("Urban Company partner earnings, Apr-Dec 2025", "https://investorrelations.urbancompany.com/esg")
BCG = ("BCG creator economy report, 2025, as reported in the press",
       "https://www.etvbharat.com/en/!technology/the-reality-of-content-creator-earnings-in-india-only-a-handful-earn-handsome-income-enn25050502714")

WEEKDAY_DEMAND = np.array([0.88, 0.90, 0.94, 0.98, 1.10, 1.22, 1.16])  # Monday to Sunday. Our assumption.
WARM_UP_DAYS = 90  # Generated first, then dropped, so that payments are already flowing on day one.
SLOW_CHANGE_DAYS = 40
TIME_EARNING = 0.90  # Breaks, blocked accounts and drops take the rest, so that averages still match.
OPENING_CASH = 0.7  # Share of the usual cushion that a worker starts with.


@dataclass(frozen=True)
class Source:
    """Someone who pays gig workers."""

    name: str
    payout_days: int  # Average days between payouts
    regular: bool = True  # Irregular sources pay on unpredictable days, in unpredictable amounts.


@dataclass(frozen=True)
class WorkType:
    name: str
    income_spread: float
    cushion_days: int  # Days of living money usually kept. People who are paid rarely keep more.
    spend_rates: tuple[float, float]  # Share of money above the cushion that is spent each day
    sources: tuple[Source, Source, Source]


WORK_TYPES = (
    WorkType("Delivery and rides", 0.50, 5, (0.03, 0.25),
             (Source("Swiggy", 1), Source("Uber", 1), Source("Rapido", 1))),
    WorkType("Home services", 0.315, 8, (0.03, 0.20),
             (Source("Urban Company", 7), Source("NoBroker", 7), Source("Office contracts", 4, regular=False))),
    # No reliable figure is published for freelancers. Their income is our assumption.
    WorkType("Freelancer", 0.60, 25, (0.02, 0.08),
             (Source("Upwork", 10, regular=False), Source("Fiverr", 14), Source("Direct clients", 21, regular=False))),
    WorkType("Creator", 0.94, 35, (0.02, 0.08),
             (Source("YouTube", 30), Source("Instagram", 30), Source("Brand deals", 20, regular=False))),
)


@dataclass
class Budget:
    """How a worker spends. Works for one worker or an array of workers."""

    living_cost: float | np.ndarray  # food, travel and rent per day
    cushion_days: float | np.ndarray
    spend_rate: float | np.ndarray

    @property
    def cushion(self):
        return self.living_cost * self.cushion_days

    @property
    def opening_balance(self):
        return self.cushion * OPENING_CASH

    def after_spending(self, balance):
        """Money left at the end of the day."""
        balance = np.maximum(balance - self.living_cost, 0)
        return balance - self.spend_rate * np.maximum(balance - self.cushion, 0)


@dataclass
class WorkerGroup:
    payouts: np.ndarray  # workers x days x sources, in rupees
    work_type: np.ndarray  # position in WORK_TYPES
    budget: Budget

    @property
    def income(self) -> np.ndarray:
        return self.payouts.sum(axis=2)

    def pick(self, rows) -> "WorkerGroup":
        budget = self.budget
        return WorkerGroup(self.payouts[rows], self.work_type[rows],
                           Budget(budget.living_cost[rows], budget.cushion_days[rows], budget.spend_rate[rows]))


def create_workers(count: int, days: int, seed: int, world: World = World()) -> WorkerGroup:
    """Worker 0 has the first work type, worker 1 the second, and so on in turn."""
    rng = np.random.default_rng(seed)
    total_days = days + WARM_UP_DAYS
    work_type = np.arange(count) % len(WORK_TYPES)
    types = [WORK_TYPES[i] for i in work_type]

    median = np.array(world.middle_months)[work_type]
    spread = np.array([item.income_spread for item in types])
    typical_income = median / 30 / TIME_EARNING * np.exp(np.clip(rng.normal(0, 1, count), -2.5, 2.5) * spread)
    work_chance = rng.uniform(0.80, 0.97, count)
    daily_income = typical_income / (work_chance * WEEKDAY_DEMAND.mean())
    earned = daily_income[:, None] * _daily_pattern(rng, count, total_days, work_chance, world)
    earned_by_source = earned[:, :, None] * _source_mix(rng, count)[:, None, :]

    payouts = np.empty_like(earned_by_source)
    for position in range(earned_by_source.shape[2]):
        sources = [item.sources[position] for item in types]
        blocked = _random_spells(rng, count, total_days, start_chance=1 / 500, mean_length=25)
        payouts[:, :, position] = _pay_out(rng, earned_by_source[:, :, position] * ~blocked, sources)

    spend_low, spend_high = np.array([item.spend_rates for item in types]).T
    return WorkerGroup(
        payouts=np.round(payouts[:, WARM_UP_DAYS:]),
        work_type=work_type,
        budget=Budget(
            living_cost=np.round(typical_income * rng.uniform(0.55, 0.80, count)),
            cushion_days=np.array([item.cushion_days for item in types], dtype=float),
            spend_rate=rng.uniform(spend_low, spend_high),
        ),
    )


def _daily_pattern(rng, count, days, work_chance, world):
    """What each day earns, as a multiple of the worker's usual daily income."""
    daily_noise = rng.uniform(0.10, 0.26, count)
    works = rng.random((count, days)) < work_chance[:, None]
    noise = np.exp(rng.normal(0, 1, (count, days)) * daily_noise[:, None] - daily_noise[:, None] ** 2 / 2)
    weak_market = _random_spells(rng, 1, days, start_chance=0.03, mean_length=3)
    market_effect = 1 - weak_market * rng.uniform(0.05, 0.40, (count, 1))

    # Illness, broken equipment or a trip home stops nearly all work. Some workers are more exposed than others.
    away = _random_spells(rng, count, days, rng.gamma(2, 1 / world.days_between_breaks / 2, (count, 1)), mean_length=9)
    away_effect = 1 - away * rng.uniform(0.85, 1.0, (count, 1))

    # Some incomes fall and never recover, for example after losing the main client.
    has_dropped = np.cumsum(rng.random((count, days)) < 1 / world.days_between_lasting_drops, axis=1) > 0
    lasting_effect = 1 - has_dropped * rng.uniform(0.3, 0.8, (count, 1))
    demand = WEEKDAY_DEMAND[np.arange(days) % 7]
    return demand * works * noise * _slow_change(rng, count, days, world.ups_and_downs) * market_effect * away_effect * lasting_effect


def _slow_change(rng, count, days, size):
    """Good and bad spells that fade over some weeks."""
    keep = np.exp(-1 / SLOW_CHANGE_DAYS)
    level = rng.normal(0, size, count)
    levels = np.empty((count, days))
    for day in range(days):
        levels[:, day] = level
        level = keep * level + rng.normal(0, size * np.sqrt(1 - keep ** 2), count)
    return np.exp(levels - size ** 2 / 2)


def _pay_out(rng, earned, sources):
    """Hold the earnings back until each source's next payout day."""
    count, days = earned.shape
    gap = np.array([source.payout_days for source in sources])
    regular = np.array([source.regular for source in sources])
    regular_day = (np.arange(days) + rng.integers(0, 30, (count, 1))) % gap[:, None] == 0
    random_day = rng.random((count, days)) < 1 / gap[:, None]
    pays = np.where(regular[:, None], regular_day, random_day)
    size_noise = np.exp(rng.normal(-0.125, 0.5, (count, days)))

    paid, waiting = np.zeros_like(earned), np.zeros(count)
    for day in range(days):
        waiting += earned[:, day]
        paid[:, day] = np.where(pays[:, day], waiting, 0)
        waiting = np.where(pays[:, day], 0, waiting)
    return paid * np.where(regular[:, None], 1, size_noise)


def _source_mix(rng, count):
    """Each worker earns from one, two or three sources."""
    weights = rng.dirichlet([2, 2, 2], count)
    sources_used = rng.choice([1, 2, 3], count, p=[0.35, 0.45, 0.20])
    rank = np.argsort(np.argsort(-weights, axis=1), axis=1)
    weights[rank >= sources_used[:, None]] = 0
    return weights / weights.sum(axis=1, keepdims=True)


def _random_spells(rng, count, days, start_chance, mean_length):
    """Mark days inside random spells, such as illness."""
    starts = rng.random((count, days)) < start_chance
    lengths = rng.geometric(1 / mean_length, (count, days))
    days_left = np.zeros(count, dtype=int)
    active = np.zeros((count, days), dtype=bool)
    for day in range(days):
        days_left = np.maximum(days_left - 1, np.where(starts[:, day], lengths[:, day], 0))
        active[:, day] = days_left > 0
    return active


def compare_with_published(world: World = World()) -> list[dict]:
    """Our generated workers beside each published figure."""
    workers = create_workers(8_000, 140, seed=99, world=world)
    months = workers.income.reshape(8_000, 140).mean(axis=1) * 30

    def kept_working(position, days):
        """Workers who earned in every period, because the published averages leave out people who stopped."""
        income = workers.income[workers.work_type == position]
        periods = income[:, :income.shape[1] // days * days].reshape(len(income), -1, days).sum(axis=2)
        return income[(periods > 0.4 * days * income.mean(axis=1, keepdims=True)).all(axis=1)]

    on_time, creators = kept_working(0, 7), months[workers.work_type == 3]
    riders, home = on_time.mean(axis=1) * 30, kept_working(1, 28).mean(axis=1) * 30

    def far_from_average(days):
        """Share of periods more than 20% away from the rider's own average, per working day."""
        whole = on_time[:, :on_time.shape[1] // days * days].reshape(len(on_time), -1, days)
        pay = whole.sum(axis=2) / np.maximum((whole > 0).sum(axis=2), 1)
        return float((np.abs(pay / pay.mean(axis=1, keepdims=True) - 1) > 0.20).mean())

    top = lambda values, share: values[values >= np.quantile(values, 1 - share)].mean()
    daily = workers.income[workers.work_type == 0]
    weeks = daily[:, :91].reshape(len(daily), -1, 7).mean(axis=2)
    stopped = (weeks < 0.15 * daily.mean(axis=1, keepdims=True)).any(axis=1)
    rows = [
        ("Rider income a month, average", 27_814, riders.mean(), "rupees", IDINSIGHT),
        ("Rider income a month, middle rider", 24_484, np.median(riders), "rupees", IDINSIGHT),
        ("Weeks over 20% away from a rider's average", 0.22, far_from_average(7), "share", IDINSIGHT),
        ("Months over 20% away from a rider's average", 0.15, far_from_average(28), "share", IDINSIGHT),
        ("Full-time riders who stopped for a whole week", 1 - 669 / 1057, stopped.mean(), "share", IDINSIGHT),
        ("Home service income a month, average", 28_322, home.mean(), "rupees", URBAN_COMPANY),
        ("Home service, top 20%", 42_418, top(home, 0.20), "rupees", URBAN_COMPANY),
        ("Home service, top 5%", 51_673, top(home, 0.05), "rupees", URBAN_COMPANY),
        ("Creators under ₹18,000 a month (published: most)", 0.60, (creators < 18_000).mean(), "share", BCG),
        ("Creators over ₹50,000 a month (published: 8-10% earn well)", 0.09, (creators > 50_000).mean(), "share", BCG),
    ]
    return [{"name": name, "published": float(published), "ours": float(ours), "unit": unit, "source": source,
             "link": link} for name, published, ours, unit, (source, link) in rows]
