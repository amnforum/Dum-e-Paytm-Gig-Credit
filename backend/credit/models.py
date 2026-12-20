from datetime import date, timedelta

import numpy as np
from django.conf import settings
from django.db import models
from django.db.models import Q

from engine import statement
from engine.care import FREE_SKIPS
from engine.feedback import Verdict
from engine.forecast import WEEK, EarningPattern
from engine.lending import CONTRACT, LOAN_DAYS, choose_debit
from engine.neural_loan import NeuralLoan
from engine.partners import LenderMode

DEMO = "demo-"  # Usernames of demo copies: demo-<visitor>-<role>. Real accounts use a mobile number.


def demo_space(username: str) -> str:
    """Which visitor a demo account belongs to. Empty for a real account."""
    return username.split("-")[1] if username.startswith(DEMO) else ""


class WorkerQuerySet(models.QuerySet):
    def visible_to(self, admin):
        """A demo admin sees only their own demo people, never a real account."""
        space = demo_space(admin.get_username())
        if space:
            return self.filter(user__username__startswith=f"{DEMO}{space}-")
        return self.exclude(user__username__startswith=DEMO)


class Worker(models.Model):
    """A gig worker, such as a rider, freelancer or creator, with a login."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="worker")
    city = models.CharField(max_length=60)
    balance = models.FloatField(default=0, help_text="Money in the bank account")

    objects = WorkerQuerySet.as_manager()

    def __str__(self):
        return self.user.get_full_name()

    @property
    def current_loan(self):
        return self.loans.order_by("-created_at").first()

    @property
    def today(self) -> date:
        """The day this account has reached. Dummy accounts can move ahead of the real date."""
        return self.payments.latest("date").date

    @property
    def is_bank_confirmed(self) -> bool:
        return self.payments.exists() and not self.payments.filter(bank_confirmed=False).exists()

    def history(self) -> list[statement.Transaction]:
        return [item.as_transaction() for item in self.payments.all()]


class Payment(models.Model):
    """One line of the worker's payment history: money in or money out."""

    worker = models.ForeignKey(Worker, on_delete=models.CASCADE, related_name="payments")
    date = models.DateField()
    party = models.CharField(max_length=80)
    note = models.CharField(max_length=80, blank=True)
    amount = models.IntegerField(help_text="Positive is money in, negative is money out")
    balance = models.IntegerField(null=True)
    reference = models.CharField(max_length=40, blank=True)
    origin = models.CharField(max_length=40, help_text="Where this line came from, such as Paytm or a bank statement")
    bank_confirmed = models.BooleanField(help_text="False for a file the worker uploaded, because files can be changed")

    class Meta:
        ordering = ["date", "id"]

    def as_transaction(self) -> statement.Transaction:
        return statement.Transaction(self.date, self.party, self.note, self.amount, self.balance, self.reference)


class IncomeProfile(models.Model):
    """What the engine learned from the worker's payment history."""

    worker = models.OneToOneField(Worker, on_delete=models.CASCADE, related_name="income_profile")
    work_type = models.CharField(max_length=30)
    monthly_income = models.PositiveIntegerField()
    likely_monthly_income = models.PositiveIntegerField()
    monthly_living_cost = models.PositiveIntegerField()
    safe_limit = models.PositiveIntegerField()
    repay_chance = models.FloatField()
    portfolio = models.TextField(help_text="Signed work portfolio")
    details = models.JSONField(help_text="Sources, ignored credits, score and forecast")
    checked_at = models.DateTimeField(auto_now=True)


class LoanApplication(models.Model):
    worker = models.ForeignKey(Worker, on_delete=models.CASCADE, related_name="applications")
    amount = models.PositiveIntegerField()
    decision = models.CharField(max_length=20)
    repay_chance = models.FloatField()
    counter_offer = models.PositiveIntegerField(null=True)
    shared_facts = models.JSONField(help_text="Everything the lender received")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Loan(models.Model):
    worker = models.ForeignKey(Worker, on_delete=models.CASCADE, related_name="loans")
    application = models.OneToOneField(LoanApplication, on_delete=models.CASCADE, related_name="loan")
    amount = models.PositiveIntegerField()
    due = models.PositiveIntegerField()
    remaining = models.PositiveIntegerField()
    started_on = models.DateField()
    days = models.PositiveIntegerField(default=0, help_text="Days since the loan started")
    autopay_on = models.BooleanField(default=True)
    most_per_debit = models.PositiveIntegerField(help_text="The AutoPay maximum the worker approved")
    first_month = models.PositiveIntegerField(help_text="What the plan expected to repay in the first 30 days")
    living_cost = models.FloatField(help_text="A day's living cost when the loan started")
    daily_income = models.FloatField(help_text="Average daily income when the loan started")
    payout_gap = models.FloatField(help_text="Average days between payouts when the loan started")
    ai_weights = models.JSONField(null=True, help_text="The Neural Loan made for this worker. Empty if the simple rule did better")
    care_step = models.CharField(max_length=20, default="on_track")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["worker"], condition=Q(remaining__gt=0), name="one_open_loan_per_worker"),
        ]

    @property
    def today(self) -> date:
        return self.started_on + timedelta(days=self.days)

    @property
    def ai(self) -> NeuralLoan | None:
        return NeuralLoan(np.array(self.ai_weights), CONTRACT.max_share) if self.ai_weights else None

    @property
    def choose_debit(self):
        return self.ai.choose_debit if self.ai_weights else choose_debit

    @property
    def pattern(self) -> EarningPattern:
        return EarningPattern(self.daily_income, self.payout_gap)

    @property
    def skips_left(self) -> int:
        return FREE_SKIPS - self.debits.filter(status=Debit.Status.SKIPPED).count()

    @property
    def missed_weeks(self) -> int:
        """Weeks in a row in which money was expected and did not come. Bank problems do not count."""
        missed = 0
        for debit in self.debits.exclude(status=Debit.Status.ANNOUNCED).exclude(reason="bank_failed").reverse():
            if debit.status in (Debit.Status.PAID, Debit.Status.PAID_BY_WORKER):
                break
            missed += debit.status in (Debit.Status.FAILED, Debit.Status.MISSED)
        return missed

    @property
    def days_past_due(self) -> int:
        """Weeks of ₹0 that the plan itself chose are not overdue."""
        if not self.remaining:
            return 0
        return max(self.missed_weeks * WEEK, self.days - LOAN_DAYS - CONTRACT.extra_days, 0)


class Debit(models.Model):
    """One week of repayment. The amount is announced a day before the bank pays it to the lender."""

    class Status(models.TextChoices):
        ANNOUNCED = "announced"
        PAID = "paid"
        PAID_BY_WORKER = "paid_by_worker"
        NOTHING_DUE = "nothing_due"
        SKIPPED = "skipped"
        WAITING = "waiting"  # AutoPay is off and the worker has a pay link.
        MISSED = "missed"
        FAILED = "failed"

    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="debits")
    day = models.PositiveIntegerField(help_text="Day of the loan on which the bank pays")
    income = models.PositiveIntegerField(help_text="Work income since the last debit that went through")
    amount = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices)
    reason = models.CharField(max_length=20)
    remaining = models.PositiveIntegerField()
    monthly_low = models.PositiveIntegerField(help_text="Model's low estimate for the next 30 days")
    monthly_expected = models.PositiveIntegerField(help_text="Model's middle estimate for the next 30 days")
    thinking = models.JSONField(null=True, help_text="What the worker's AI saw and how it reacted")

    class Meta:
        ordering = ["day", "id"]

    @property
    def date(self) -> date:
        return self.loan.started_on + timedelta(days=self.day)

    @property
    def paid(self) -> int:
        return self.amount if self.status in (self.Status.PAID, self.Status.PAID_BY_WORKER) else 0

    @property
    def week(self) -> int:
        return self.day // WEEK + 1


class Review(models.Model):
    """What a person on the credit team thinks of one weekly decision. The next training run learns from these."""

    debit = models.OneToOneField(Debit, on_delete=models.CASCADE, related_name="review")
    verdict = models.CharField(max_length=10, choices=[(item.value, item.value) for item in Verdict])
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    reviewed_at = models.DateTimeField(auto_now=True)


class PartnerSettings(models.Model):
    """How the simulated lender and bank behave. One row for the portal, and one for each demo visitor."""

    space = models.CharField(max_length=20, unique=True, default="", blank=True)
    lender_mode = models.CharField(
        max_length=10, choices=[(mode.value, mode.value) for mode in LenderMode], default=LenderMode.AUTOMATIC.value)
    bank_works = models.BooleanField(default=True)

    @classmethod
    def current(cls, user) -> "PartnerSettings":
        return cls.objects.get_or_create(space=demo_space(user.get_username()))[0]
