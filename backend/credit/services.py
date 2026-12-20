"""The loan journey: collect payment history, build the work portfolio, apply, then repay by weekly AutoPay."""

import time
from datetime import datetime, timedelta
from functools import lru_cache

import numpy as np
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction

from credit.models import Debit, IncomeProfile, Loan, LoanApplication, PartnerSettings, Payment, Review, Worker
from engine.assistant import Assistant
from engine.care import STEPS, next_step
from engine.feedback import (AGREE_GOAL, COMPLETED_GOAL, LOW_HELD_GOAL, Verdict, check_forecasts, suggest, why_review)
from engine.forecast import MONTH, WEEK
from engine.lending import (CONTRACT, DEBIT_DAY, LOAN_DAYS, NOTICE_DAY, SHORTEST_HISTORY, LoanDesigner, fill_history)
from engine.partners import LENDER_NAME, Scenario, SimulatedLender, replay_day
from engine.portfolio import PortfolioError, PortfolioSigner, verify_portfolio, work_score
from engine.registry import Models, live_models, live_version, read as read_version
from engine.risk import account_status, measure, risk_factors
from engine.statement import Reading, StatementError, Transaction, merge, read_file, read_history
from engine.workers import Budget

CHART_MONTHS = 6
CHART_PATHS = 40
SIMULATION_PATHS = 120
LEFT_AFTER_WITHDRAWAL = 50  # Rupees, when the admin tries an empty account
Status = Debit.Status


class JourneyError(Exception):
    """The requested step is not possible right now."""


# Each of these is slow to create, so it is created once and reused.

@lru_cache
def signer() -> PortfolioSigner:
    return PortfolioSigner(settings.SECRET_KEY)


@lru_cache
def assistant() -> Assistant:
    return Assistant()


# Payment history

def create_worker(name: str, mobile: str, password: str, city: str) -> Worker:
    first_name, _, last_name = name.partition(" ")
    user = get_user_model().objects.create_user(mobile, password=password, first_name=first_name, last_name=last_name)
    return Worker.objects.create(user=user, city=city)


@transaction.atomic
def add_history(worker: Worker, items: list[Transaction], origin: str, bank_confirmed: bool) -> int:
    """Add payments that we do not have yet. Returns how many were new."""
    if _open_loan(worker):
        raise JourneyError("Repay your current loan first")
    fresh = merge(worker.history(), items)
    Payment.objects.bulk_create(
        Payment(worker=worker, date=item.date, party=item.party, note=item.note, amount=item.amount,
                balance=item.balance, reference=item.reference, origin=origin, bank_confirmed=bank_confirmed)
        for item in fresh)
    latest = worker.payments.exclude(balance=None).last()
    worker.balance = max(latest.balance, 0) if latest else 0
    worker.save()
    IncomeProfile.objects.filter(worker=worker).delete()
    return len(fresh)


def upload_statement(worker: Worker, content: bytes) -> int:
    try:
        return add_history(worker, read_file(content), origin="Uploaded statement", bank_confirmed=False)
    except StatementError as error:
        raise JourneyError(str(error)) from error


@transaction.atomic
def delete_history(worker: Worker) -> None:
    """The worker can take back their data at any time when no loan is open."""
    if _open_loan(worker):
        raise JourneyError("Your history is needed until this loan is repaid")
    worker.applications.all().delete()  # Loans and debits are deleted with their application.
    worker.payments.all().delete()
    IncomeProfile.objects.filter(worker=worker).delete()


def check_income(worker: Worker) -> IncomeProfile:
    """Read the payment history, build the work portfolio and find the safe limit."""
    if _open_loan(worker):
        raise JourneyError("Repay your current loan first")
    reading = _read(worker)
    if not reading.daily_income.any():
        raise JourneyError("We found no work income in this history. Add the account where you get paid")
    designer = _loan_designer(worker, reading)
    last_loan = worker.current_loan
    needs_trust = last_loan and last_loan.care_step == "lender"
    limit = 0 if needs_trust else designer.safe_limit()
    weeks_paid, weeks_asked = _payment_record(worker)
    score = work_score(reading.daily_income, float(designer.next_month["middle"][0]),
                       designer.budget.living_cost * MONTH, weeks_paid, weeks_asked)
    likely_month = designer.likely_monthly_income()
    months = designer.futures[:, :CHART_MONTHS * MONTH].reshape(-1, CHART_MONTHS, MONTH).sum(axis=2)
    facts = {
        "name": worker.user.get_full_name(), "work_type": reading.work_type, "paid_by": list(reading.by_source),
        "days_of_history": len(reading.daily_income), "average_month": round(designer.pattern.daily_income * MONTH),
        "careful_month": round(likely_month), "work_score": score["total"], "other_loans_a_month": reading.other_loans,
        "weeks_paid_on_time": f"{weeks_paid} of {weeks_asked}", "bank_confirmed": worker.is_bank_confirmed,
        "safe_limit": limit,
    }
    profile, _ = IncomeProfile.objects.update_or_create(worker=worker, defaults={
        "work_type": reading.work_type, "monthly_income": facts["average_month"],
        "likely_monthly_income": facts["careful_month"],
        "monthly_living_cost": round(designer.budget.living_cost * MONTH), "safe_limit": limit,
        "repay_chance": designer.design(limit).repay_chance if limit else 0, "portfolio": signer().sign(facts),
        "details": {
            "score": score, "by_source": reading.by_source, "ignored": reading.ignored, "facts": facts,
            "days_seen": len(reading.daily_income), "days_needed": SHORTEST_HISTORY,
            "monthly_history": _by_month(reading.daily_income),
            "monthly_futures": {
                "paths": months[:CHART_PATHS].round().tolist(),
                "low": np.quantile(months, 0.10, axis=0).round().tolist(),
                "middle": np.quantile(months, 0.50, axis=0).round().tolist(),
            },
        },
    })
    return profile


# Choosing a loan

def try_amount(worker: Worker, amount: int) -> dict:
    """Show the worker what this loan would be like. Nothing is saved."""
    _check_can_borrow(worker, amount)
    designer = _loan_designer(worker, _read(worker))
    return designer.describe(designer.design(amount), amount)


def simulate(worker: Worker, amount: int) -> dict:
    """For the admin: create this person's own AI, run the loan in every possible future and show its inside."""
    if not IncomeProfile.objects.filter(worker=worker).exists():
        raise JourneyError("This person has not shared their income yet")
    _check_amount(amount)
    designer = _loan_designer(worker, _read(worker))
    designer.forget_tests()  # So that the time shown is the time of a real test
    started = time.perf_counter()
    ai = designer.create_ai(amount)
    created = time.perf_counter()
    design = designer.design(amount)
    tested = time.perf_counter()
    owed_each_week = design.owed[:, WEEK - 1::WEEK]
    return designer.describe(design, amount) | {
        "network": ai.drawing(), "parameters": ai.weights.size, "used_own_ai": design.ai is not None,
        "created_ms": (created - started) * 1000, "tested_ms": (tested - created) * 1000,
        "futures": len(designer.futures), "next_month_low": round(designer.next_month["low"][0]),
        "next_month_middle": round(designer.next_month["middle"][0]),
        "owed_paths": owed_each_week[:SIMULATION_PATHS].round(3).tolist(),
        "owed_middle": np.median(owed_each_week, axis=0).round(3).tolist(),
    }


def assess_risk(worker: Worker) -> dict:
    """For the admin: the risk of the open loan from today on, or of a new loan at this person's limit."""
    profile = IncomeProfile.objects.filter(worker=worker).first()
    if not profile:
        raise JourneyError("This person has not shared their income yet")
    reading, loan = _read(worker), _open_loan(worker)
    designer = _loan_designer(worker, reading)
    expected = float(designer.next_month["middle"][0])
    if loan:
        exposure, repayment = loan.remaining, monthly_guide(profile, loan)["to_loan"]
        unpaid = designer.unpaid_from_today(loan.choose_debit, loan.due, loan.remaining, loan.days, loan.pattern,
                                            loan.living_cost, loan.most_per_debit)
    else:
        amount = profile.safe_limit or CONTRACT.min_loan
        design = designer.design(amount)
        exposure, repayment = int(CONTRACT.amount_due(amount)), design.first_month
        unpaid = design.owed[:, -1] * exposure
    risk = measure(unpaid, designer.pass_mark)
    return risk | {
        "is_open_loan": bool(loan), "exposure": exposure, "futures": len(unpaid), "model_version": live_version(),
        "days_past_due": loan.days_past_due if loan else 0,
        "account_status": account_status(loan.days_past_due) if loan else "No open loan",
        "recommendation": _recommend(risk, loan, profile.safe_limit, worker.is_bank_confirmed),
        "factors": risk_factors(reading.daily_income, reading.by_source, expected, designer.budget.living_cost * MONTH,
                                reading.other_loans, repayment, *_payment_record(worker), worker.is_bank_confirmed),
    }


def _recommend(risk, loan, limit, bank_confirmed) -> str:
    if loan:
        if loan.care_step != "on_track":
            return STEPS[loan.care_step]
        return "Review the repayment plan with the borrower" if risk["grade"] == "D" else (
            "Continue as planned" if risk["within_policy"] else "Monitor weekly. No action is needed now")
    if not limit:
        return "Not eligible at present. Review again when new income is recorded"
    return f"Eligible for up to ₹{limit:,}" if bank_confirmed else "Confirm the income with the bank before lending"


@transaction.atomic
def apply_for_loan(worker: Worker, amount: int) -> LoanApplication:
    """The worker agrees to share the portfolio and to a weekly AutoPay with a maximum."""
    profile = _check_can_borrow(worker, amount)
    try:
        portfolio = verify_portfolio(profile.portfolio, signer().public_key)
    except PortfolioError as error:
        raise JourneyError("Your work portfolio has expired. Check your limit again") from error

    reading = _read(worker)
    designer = _loan_designer(worker, reading)
    design = designer.design(amount)
    decision = SimulatedLender(PartnerSettings.current(worker.user).lender_mode).review(amount, portfolio)
    application = LoanApplication.objects.create(
        worker=worker, amount=amount, decision=decision, shared_facts=portfolio, repay_chance=design.repay_chance,
        counter_offer=profile.safe_limit if decision == "too_large" and profile.safe_limit else None,
    )
    if decision == "approved":
        due = int(CONTRACT.amount_due(amount))
        Loan.objects.create(
            worker=worker, application=application, amount=amount, due=due, remaining=due,
            started_on=worker.today + timedelta(days=1), most_per_debit=int(CONTRACT.most_per_debit(due)),
            first_month=round(design.first_month),
            living_cost=designer.budget.living_cost, daily_income=designer.pattern.daily_income,
            payout_gap=designer.pattern.payout_gap, ai_weights=design.ai.weights.tolist() if design.ai else None)
    return application


# Repaying

@transaction.atomic
def pass_days(worker: Worker, scenario: Scenario, days: int) -> None:
    """Let days pass for a dummy account. Work, spending and debits happen as they would in real life."""
    for _ in range(days):
        loan = _open_loan(worker)
        if not loan:
            break
        _live_one_day(worker, loan, Scenario(scenario))


@transaction.atomic
def switch_autopay(worker: Worker, on: bool) -> None:
    """A worker may cancel AutoPay at any time. The loan stays, so the next amounts come as pay links."""
    loan = _need_loan(worker)
    loan.autopay_on = on
    old, new = (Status.WAITING, Status.ANNOUNCED) if on else (Status.ANNOUNCED, Status.WAITING)
    loan.debits.filter(status=old, day__gte=loan.days).update(status=new, reason="steady" if on else "autopay_off")
    _update_care(loan)


@transaction.atomic
def skip_week(worker: Worker) -> None:
    """UPI lets a customer opt out of one debit. Two free skips make that a normal choice and not a missed payment."""
    loan = _need_loan(worker)
    debit = loan.debits.last()
    if not debit or debit.status not in (Status.ANNOUNCED, Status.WAITING):
        raise JourneyError("There is no payment to skip right now")
    if not loan.skips_left:
        raise JourneyError("You have used both free skips. The amount already follows your income")
    debit.status, debit.reason = Status.SKIPPED, "skipped"
    debit.save()


@transaction.atomic
def pay_now(worker: Worker, amount: int) -> None:
    """The worker pays from the pay link, or pays early. The money goes straight to the lender."""
    loan = _need_loan(worker)
    amount = min(amount, loan.remaining)
    if amount > worker.balance:
        raise JourneyError("This amount is more than your account balance. Choose a lower amount")
    debit = loan.debits.last()
    if not debit or debit.status != Status.WAITING:
        debit = Debit(loan=loan, day=loan.days, income=_income_since_last_debit(loan, _read(worker)), monthly_low=0,
                      monthly_expected=0)
    debit.amount, debit.day = amount, loan.days
    _settle(worker, loan, debit, Status.PAID_BY_WORKER, "paid_by_you")


def _live_one_day(worker, loan, scenario):
    """The same order as the engine's tests: the debit runs in the morning, then the day's work, then the notice."""
    today = loan.today
    if loan.days % WEEK == DEBIT_DAY:
        _run_debit(worker, loan)
    _earn_and_spend(worker, today, scenario)
    if loan.remaining and loan.days % WEEK == NOTICE_DAY:
        _announce(worker, loan)
        if scenario == Scenario.EMPTY_ACCOUNT:
            _move_money(worker, Transaction(today, "ATM CASH", "WITHDRAWAL", -max(int(worker.balance) - LEFT_AFTER_WITHDRAWAL, 0)))
    loan.days += 1
    _update_care(loan)


def _earn_and_spend(worker, today, scenario):
    for item in replay_day(worker.history(), today, scenario):
        amount = max(item.amount, -int(worker.balance))  # Nobody can spend more than the account holds.
        if amount:
            _move_money(worker, Transaction(today, item.party, item.note, amount))


def _move_money(worker, item):
    worker.balance += item.amount
    worker.save()
    Payment.objects.create(worker=worker, date=item.date, party=item.party, note=item.note, amount=item.amount,
                           balance=round(worker.balance), origin="Paytm", bank_confirmed=True)


def _announce(worker, loan):
    """Choose the amount a day before the debit and tell the worker, as UPI AutoPay requires."""
    loan.debits.filter(status=Status.WAITING).update(status=Status.MISSED, reason="missed")
    reading = _read(worker)
    income = _income_since_last_debit(loan, reading)
    next_month = live_models().forecaster.next_month(fill_history(reading.daily_income)[0])
    low = float(next_month["low"][0])

    def facts(expected_low):
        return (income, worker.balance, loan.due, loan.remaining, LOAN_DAYS - loan.days, loan.pattern, expected_low,
                loan.living_cost, loan.most_per_debit)

    amount = int(loan.choose_debit(*facts(low)))
    held_back = amount < int(loan.choose_debit(*facts(np.inf)))
    if not amount:
        status = Status.NOTHING_DUE
    else:
        status = Status.ANNOUNCED if loan.autopay_on else Status.WAITING
    Debit.objects.create(
        loan=loan, day=loan.days + 1, income=income, amount=amount, status=status, remaining=loan.remaining,
        reason=_reason(loan, amount, income, held_back), monthly_low=round(low),
        monthly_expected=round(float(next_month["middle"][0])),
        thinking=loan.ai.show_thinking(*facts(low)) if loan.ai and amount else None)


def _run_debit(worker, loan):
    """The bank pays all of the announced amount to the lender, or none of it."""
    debit = loan.debits.filter(status=Status.ANNOUNCED).last()
    if not debit:
        return
    debit.amount = min(debit.amount, loan.remaining)
    if not PartnerSettings.current(worker.user).bank_works:
        debit.status, debit.reason = Status.FAILED, "bank_failed"
        debit.save()
    elif worker.balance < debit.amount:
        debit.status, debit.reason = Status.FAILED, "low_balance"
        debit.save()
    else:
        _settle(worker, loan, debit, Status.PAID, debit.reason)


def _settle(worker, loan, debit, status, reason):
    _move_money(worker, Transaction(loan.today, LENDER_NAME, "LOAN REPAYMENT", -debit.amount))
    loan.remaining -= debit.amount
    debit.status, debit.reason = status, reason if loan.remaining else "loan_closed"
    debit.remaining = loan.remaining
    debit.save()
    _update_care(loan)


def _update_care(loan):
    """Decide what help or reminder this loan needs today."""
    last_income = loan.worker.payments.filter(amount__gt=0).last()
    quiet_days = (loan.today - last_income.date).days if last_income else 0
    overdue = loan.remaining > 0 and loan.days > LOAN_DAYS + CONTRACT.extra_days
    loan.care_step = next_step(loan.missed_weeks, loan.autopay_on, quiet_days, loan.payout_gap, overdue)
    loan.save()


def _income_since_last_debit(loan, reading) -> int:
    """Money from work that has not been part of a repayment yet. Reads only the days of this loan."""
    last_paid = loan.debits.filter(status__in=(Status.PAID, Status.PAID_BY_WORKER)).last()
    days = loan.days + 1 - (last_paid.day if last_paid else 0)
    return int(reading.daily_income[-min(days, len(reading.daily_income)):].sum()) if days > 0 else 0


def _reason(loan, amount, income, held_back) -> str:
    if not amount:
        return "living_money_first" if income else "no_income"
    if not loan.autopay_on:
        return "autopay_off"
    if income > 1.3 * loan.pattern.usual_income:
        return "good_week"
    if income < 0.6 * loan.pattern.usual_income:
        return "bad_week"
    return "careful_month" if held_back else "steady"


# Feedback for the next training run

def feedback(workers) -> dict:
    """How the live model does with the accounts in the portal, the decisions to review, and what the reviews would change."""
    version = live_version()
    run, test = read_version(version), read_version(version, "test")
    since = datetime.fromisoformat(run.get("approval", {}).get("at") or run["started"])
    decided = Debit.objects.filter(loan__worker__in=workers, monthly_low__gt=0).exclude(status__in=(Status.ANNOUNCED, Status.WAITING)).exclude(
        income=0, amount=0).select_related("loan__worker__user", "review")
    reviewed = [debit for debit in decided if hasattr(debit, "review") and debit.review.reviewed_at >= since]
    verdicts = [debit.review.verdict for debit in reviewed]
    asked = [debit for debit in decided if debit.status in (Status.PAID, Status.PAID_BY_WORKER, Status.FAILED, Status.MISSED)
             and debit.reason != "bank_failed"]
    forecasts = [item for loan in Loan.objects.filter(worker__in=workers).select_related("worker__user")
                 for item in _past_forecasts(loan)]
    return {
        "version": version, "since": since,
        "tested": {"low_held": test["forecast"]["low_estimate_held"], "forecast_error": test["forecast"]["error_rupees"],
                   "completed": 1 - test["repayment"]["neural_loan"]["failed_debits"]},
        "live": {
            "low_held": _share([item["held"] for item in forecasts]),
            "completed": _share([bool(debit.paid) for debit in asked]),
            "agreed": _share([verdict == Verdict.RIGHT for verdict in verdicts]),
            "forecast_error": {"value": float(np.mean([item["error"] for item in forecasts])) if forecasts else None,
                               "count": len(forecasts)},
        },
        "goals": {"low_held": LOW_HELD_GOAL, "completed": COMPLETED_GOAL, "agreed": AGREE_GOAL},
        "decisions": sorted(({
            "id": debit.id, "worker_id": debit.loan.worker_id, "worker_name": str(debit.loan.worker), "week": debit.week,
            "income": debit.income, "amount": debit.amount, "monthly_low": debit.monthly_low, "status": debit.status,
            "why": why_review(debit.income, debit.amount, debit.status),
            "verdict": debit.review.verdict if debit in reviewed else None,
            "reviewer": debit.review.reviewer.get_full_name() if debit in reviewed and debit.review.reviewer else None,
        } for debit in decided), key=lambda item: (item["why"] is None, -item["week"])),
        "next_run": suggest(verdicts, run["settings"]),
    }


def review_decision(debit: Debit, verdict: str, reviewer) -> None:
    Review.objects.update_or_create(debit=debit, defaults={"verdict": verdict, "reviewer": reviewer})


def _past_forecasts(loan) -> list[dict]:
    """Every forecast made during this loan whose 30 days are over."""
    worker = loan.worker
    daily_income = read_history(worker.history(), owner=worker.user.get_full_name(), skip=LENDER_NAME).daily_income
    first_day = worker.today - timedelta(days=len(daily_income) - 1)
    return check_forecasts(daily_income, [((debit.date - first_day).days, debit.monthly_low, debit.monthly_expected)
                                          for debit in loan.debits.filter(monthly_low__gt=0)])


def _share(answers: list[bool]) -> dict:
    return {"value": float(np.mean(answers)) if answers else None, "count": len(answers)}


# Shared helpers

def fresh_profile(worker: Worker) -> IncomeProfile | None:
    """The income check, unless a loan has already been taken on it."""
    profile = IncomeProfile.objects.filter(worker=worker).first()
    loan = worker.current_loan
    return None if profile and loan and loan.created_at > profile.checked_at else profile


def monthly_guide(profile: IncomeProfile | None, loan: Loan | None) -> dict | None:
    """What next month may look like: money in, loan, living cost, and what is left."""
    if not profile:
        return None
    if loan and loan.remaining:
        latest = loan.debits.exclude(monthly_expected=0).last()
        recent = [debit.paid for debit in loan.debits.exclude(status=Status.ANNOUNCED).reverse()[:4]]
        # The plan stands in for the weeks of the first month that have not happened yet.
        weekly = np.mean(recent + [loan.first_month * WEEK / MONTH] * (4 - len(recent)))
        to_loan = min(round(weekly * MONTH / WEEK), loan.remaining)
        expected = latest.monthly_expected if latest else profile.details["monthly_futures"]["middle"][0]
        low = latest.monthly_low if latest else profile.details["monthly_futures"]["low"][0]
    else:
        to_loan, expected, low = 0, *(profile.details["monthly_futures"][name][0] for name in ("middle", "low"))
    living = profile.monthly_living_cost
    return {"expected": round(expected), "low": round(low), "to_loan": to_loan, "living_cost": living,
            "left": round(expected - to_loan - living)}


def _read(worker) -> Reading:
    loan = _open_loan(worker)
    try:
        return read_history(worker.history(), owner=worker.user.get_full_name(), skip=LENDER_NAME,
                            today=loan and loan.today)
    except StatementError as error:
        raise JourneyError("Add your payment history first") from error


def _by_month(daily_income) -> list[float]:
    """Totals for each full 30 days, oldest first. A new user may have less than one month."""
    whole = daily_income[len(daily_income) % MONTH:] if len(daily_income) >= MONTH else daily_income
    return whole.reshape(-1, min(MONTH, len(whole))).sum(axis=1).tolist()


def _payment_record(worker) -> tuple[int, int]:
    """Weeks paid, out of the weeks in which a payment was expected."""
    asked = Debit.objects.filter(loan__worker=worker, status__in=(
        Status.PAID, Status.PAID_BY_WORKER, Status.MISSED, Status.FAILED)).exclude(reason="bank_failed")
    return asked.filter(status__in=(Status.PAID, Status.PAID_BY_WORKER)).count(), asked.count()


def _check_can_borrow(worker, amount) -> IncomeProfile:
    if _open_loan(worker):
        raise JourneyError("You already have a loan")
    profile = fresh_profile(worker)
    if not profile:
        raise JourneyError("Check your limit first")
    _check_amount(amount)
    return profile


def _check_amount(amount):
    if not CONTRACT.min_loan <= amount <= CONTRACT.max_loan:
        raise JourneyError(f"Choose between ₹{CONTRACT.min_loan:,} and ₹{CONTRACT.max_loan:,}")


def _open_loan(worker):
    return worker.loans.filter(remaining__gt=0).first()


def _need_loan(worker) -> Loan:
    loan = _open_loan(worker)
    if not loan:
        raise JourneyError("You have no open loan")
    return loan


def _loan_designer(worker, reading):
    budget = reading.budget
    return _saved_designer(live_models(), worker.balance, tuple(reading.daily_income), budget.living_cost, budget.cushion_days,
                           budget.spend_rate)


@lru_cache(maxsize=8)
def _saved_designer(models: Models, balance, daily_income, *budget) -> LoanDesigner:
    """Kept for a while, so that trying another amount is quick."""
    return LoanDesigner(models, np.array(daily_income), Budget(*budget), balance)
