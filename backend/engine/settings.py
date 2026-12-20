"""Everything that can be changed before a training run. The Model Studio builds its form from this file.

The lending rules, such as the 30% limit, are not here. They belong to the contract with the worker, not to training.
"""

from pydantic import BaseModel, ConfigDict, Field


class Group(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class World(Group):
    """How the generated gig workers earn. The defaults are fitted to the published Indian figures."""

    rider_month: int = Field(24_484, ge=8_000, le=80_000, title="Delivery and rides, middle month (₹)", description="Published by IDinsight")
    home_month: int = Field(26_950, ge=8_000, le=80_000, title="Home services, middle month (₹)", description="Fitted to Urban Company")
    freelancer_month: int = Field(25_000, ge=8_000, le=80_000, title="Freelancer, middle month (₹)", description="Our assumption")
    creator_month: int = Field(14_190, ge=5_000, le=80_000, title="Creator, middle month (₹)", description="Fitted to BCG")
    ups_and_downs: float = Field(0.16, ge=0, le=0.6, title="Ups and downs", description="How much income drifts over some weeks")
    days_between_breaks: int = Field(65, ge=15, le=400, title="Days between breaks", description="Illness, a broken bike or a trip home")
    days_between_lasting_drops: int = Field(1_500, ge=200, le=10_000, title="Days between lasting drops", description="For example, losing the main client")

    @property
    def middle_months(self) -> tuple[int, ...]:
        """In the order of WORK_TYPES."""
        return self.rider_month, self.home_month, self.freelancer_month, self.creator_month


class Data(Group):
    """How many generated people each dataset has."""

    income_people: int = Field(10_000, ge=2_000, le=20_000, title="People for the income model", description="Also used as the pool of possible futures")
    practice_people: int = Field(16_000, ge=2_000, le=24_000, title="People for practice loans", description="The loan model learns on these")
    pass_mark_people: int = Field(700, ge=100, le=1_500, title="People for the pass mark", description="Kept apart from training")
    test_people: int = Field(1_000, ge=200, le=2_000, title="People for the final test", description="Going live needs at least 1,000")
    draw: int = Field(0, ge=0, le=99, title="Training draw", description="Another number creates different training people. The test people stay the same")


class IncomeModel(Group):
    """The model that predicts next month's income."""

    trees: int = Field(150, ge=20, le=500, title="Trees", description="More can learn finer patterns, and take longer")
    learning_rate: float = Field(0.06, ge=0.01, le=0.3, title="Learning rate", description="Size of each correction")
    leaves: int = Field(15, ge=4, le=63, title="Leaves in a tree", description="How detailed each tree may be")


class LoanModel(Group):
    """The network that writes each worker's own small AI. The costs say what a good loan means."""

    steps: int = Field(3_000, ge=100, le=8_000, title="Training steps", description="Rounds of practice loans")
    batch: int = Field(512, ge=64, le=1_024, title="Loans in each step", description="Practised side by side")
    learning_rate: float = Field(0.002, ge=0.0001, le=0.02, title="Learning rate", description="Size of each correction")
    late_cost: float = Field(6.0, ge=0, le=30, title="Cost of a late loan", description="Money still owed in week 26")
    unpaid_cost: float = Field(6.0, ge=0, le=30, title="Cost of an unpaid loan", description="Money still owed in week 32")
    behind_cost: float = Field(1.0, ge=0, le=10, title="Cost of falling behind", description="During the loan")
    short_cost: float = Field(1.7, ge=0, le=10, title="Cost of low-balance days", description="Days below essential expenses. Higher protects the worker more")


class Settings(Group):
    world: World = Field(World(), title="How people earn")
    data: Data = Field(Data(), title="Size of the datasets")
    income_model: IncomeModel = Field(IncomeModel(), title="Income model")
    loan_model: LoanModel = Field(LoanModel(), title="Loan model")


FULL = Settings()
QUICK = Settings(data=Data(income_people=2_000, practice_people=2_000, pass_mark_people=100, test_people=200),
                 loan_model=LoanModel(steps=300))
