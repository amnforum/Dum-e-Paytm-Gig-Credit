"""What each portal sends and sees."""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from credit import demo
from credit.models import Debit, LoanApplication, PartnerSettings, Worker
from credit.services import fresh_profile, monthly_guide
from engine.assistant import explain
from engine.care import STEPS
from engine.feedback import Verdict
from engine.forecast import WEEK
from engine.lending import CONTRACT, LOAN_DAYS
from engine.partners import Scenario
from engine.risk import account_status

LARGEST_FILE = 5_000_000  # Bytes
LATEST_PAYMENTS = 5
LENDER_SEES = ("work_type", "paid_by", "days_of_history", "average_month", "careful_month", "work_score",
               "other_loans_a_month", "weeks_paid_on_time", "bank_confirmed", "safe_limit")


class LoginSerializer(serializers.Serializer):
    mobile = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)


class DemoSerializer(serializers.Serializer):
    role = serializers.ChoiceField(demo.ROLES)


class NewWorkerSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=60)
    mobile = serializers.RegexField(r"^[6-9]\d{9}$", error_messages={"invalid": "Enter a 10-digit mobile number"})
    city = serializers.CharField(max_length=60)
    password = serializers.CharField(min_length=8, trim_whitespace=False,
                                     error_messages={"min_length": "Use at least 8 characters"})

    def validate_mobile(self, mobile):
        if get_user_model().objects.filter(username=mobile).exists():
            raise serializers.ValidationError("This mobile number already has an account")
        return mobile


class ConsentSerializer(serializers.Serializer):
    consent = serializers.BooleanField()

    def validate_consent(self, consent):
        if not consent:
            raise serializers.ValidationError("We need your consent to read your income")
        return consent


class StatementSerializer(serializers.Serializer):
    file = serializers.FileField()

    def validate_file(self, file):
        if file.size > LARGEST_FILE:
            raise serializers.ValidationError("This file is too large. Choose the last 6 months")
        return file


class AmountSerializer(serializers.Serializer):
    amount = serializers.IntegerField(min_value=1)


class AutoPaySerializer(serializers.Serializer):
    on = serializers.BooleanField()


class TextSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=500)


class DemoStageSerializer(serializers.Serializer):
    stage = serializers.ChoiceField(demo.STAGES)


class DemoWeekSerializer(serializers.Serializer):
    scenario = serializers.ChoiceField([item.value for item in Scenario])


class PassDaysSerializer(DemoWeekSerializer):
    days = serializers.IntegerField(min_value=1, max_value=35)


class ReviewSerializer(serializers.Serializer):
    verdict = serializers.ChoiceField([item.value for item in Verdict])


class PartnerSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PartnerSettings
        fields = ["lender_mode", "bank_works"]


class ApplicationSerializer(serializers.ModelSerializer):
    worker_name = serializers.CharField(source="worker.user.get_full_name")

    class Meta:
        model = LoanApplication
        fields = ["id", "worker_id", "worker_name", "amount", "decision", "repay_chance", "counter_offer", "created_at"]


class DebitSerializer(serializers.ModelSerializer):
    message = serializers.SerializerMethodField()

    class Meta:
        model = Debit
        fields = ["id", "week", "day", "date", "income", "amount", "status", "remaining", "reason", "message"]

    def get_message(self, debit):
        return explain(debit.reason)


class EngineDebitSerializer(DebitSerializer):
    class Meta(DebitSerializer.Meta):
        fields = DebitSerializer.Meta.fields + ["monthly_low", "thinking"]


def describe_user(user) -> dict | None:
    if not user.is_authenticated:
        return None
    return {"name": user.get_full_name() or user.username, "is_admin": user.is_staff,
            "demo_role": demo.role_of(user)}


def describe_worker(worker: Worker) -> dict:
    """The worker's own view."""
    profile, loan = fresh_profile(worker), worker.current_loan
    if loan and loan.remaining:
        stage = "loan"
    elif profile:
        stage = "limit"
    else:
        stage = "repaid" if loan else "connect"
    return {
        "stage": stage,
        "name": worker.user.get_full_name(),
        "city": worker.city,
        "balance": round(worker.balance),
        "history": _describe_history(worker),
        "received": _describe_received(worker),
        "profile": profile and _describe_profile(profile),
        "guide": monthly_guide(getattr(worker, "income_profile", None), loan),
        "loan": loan and _describe_loan(loan),
        "debits": DebitSerializer(loan.debits, many=True).data if loan else [],
        "terms": {"max_share": CONTRACT.max_share, "cost_rate": CONTRACT.cost_rate, "minimum": CONTRACT.min_loan,
                  "maximum": CONTRACT.max_loan, "weeks": LOAN_DAYS // WEEK, "extra_weeks": CONTRACT.extra_days // WEEK},
    }


def summarise_worker(worker: Worker) -> dict:
    """One row in the admin's list of workers."""
    loan = worker.current_loan
    profile = getattr(worker, "income_profile", None)
    return {
        "id": worker.id, "name": worker.user.get_full_name(), "mobile": demo.shown_mobile(worker.user), "city": worker.city,
        "work_type": profile and profile.work_type,
        "sources": list(profile.details["by_source"]) if profile else [],
        "monthly_income": profile and profile.monthly_income,
        "safe_limit": profile and profile.safe_limit,
        "loan": loan and _describe_loan(loan),
        "account_status": account_status(loan.days_past_due) if loan and loan.remaining else None,
    }


def describe_worker_for_admin(worker: Worker) -> dict:
    """The admin's engine view of one worker."""
    profile, loan = getattr(worker, "income_profile", None), worker.current_loan
    applications = worker.applications.select_related("worker__user")
    return summarise_worker(worker) | {
        "balance": round(worker.balance),
        "history": _describe_history(worker),
        "profile": profile and _describe_profile(profile) | {"ignored": profile.details["ignored"],
                                                             "repay_chance": profile.repay_chance},
        "network": loan.ai.drawing() if loan and loan.ai else None,
        "debits": EngineDebitSerializer(loan.debits, many=True).data if loan else [],
        "applications": ApplicationSerializer(applications, many=True).data,
    }


def _describe_history(worker):
    payments = worker.payments.all()
    if not payments:
        return None
    return {"payments": len(payments), "from": payments[0].date, "to": worker.today,
            "origins": sorted({item.origin for item in payments}), "bank_confirmed": worker.is_bank_confirmed}


def _describe_received(worker):
    """The money that came in, for the worker's own eyes only."""
    money_in = [item for item in worker.payments.all() if item.amount > 0]
    return {"total": sum(item.amount for item in money_in), "count": len(money_in),
            "latest": [{"id": item.id, "date": item.date, "from": item.party, "amount": item.amount}
                       for item in money_in[:-LATEST_PAYMENTS - 1:-1]]}


def _describe_profile(profile):
    details = profile.details
    return {
        "work_type": profile.work_type,
        "monthly_income": profile.monthly_income,
        "likely_monthly_income": profile.likely_monthly_income,
        "monthly_living_cost": profile.monthly_living_cost,
        "safe_limit": profile.safe_limit,
        "lender_sees": {name: details["facts"][name] for name in LENDER_SEES},
        "not_counted": len(details["ignored"]),
        **{name: details[name] for name in ("by_source", "score", "days_seen", "days_needed", "monthly_history",
                                            "monthly_futures")},
    }


def _describe_loan(loan):
    return {
        "amount": loan.amount, "due": loan.due, "remaining": loan.remaining, "autopay_on": loan.autopay_on,
        "most_per_debit": loan.most_per_debit, "skips_left": loan.skips_left, "days": loan.days,
        "missed_weeks": loan.missed_weeks, "care_step": loan.care_step, "care": STEPS[loan.care_step],
    }
