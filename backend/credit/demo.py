"""Demo accounts without a password. Every visitor gets private copies, so nobody can spoil the demo of another."""

import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from credit.models import DEMO, Debit, PartnerSettings, Payment, Worker, demo_space

RAHUL, SAHANA = "9000000001", "9000000002"  # Made by setup_demo. The copies are made from these two.
ORIGINALS = {"rahul": RAHUL, "sahana": SAHANA}
ROLES = (*ORIGINALS, "admin")
KEEP = timedelta(days=1)
MOST_VISITORS = 200


class DemoError(Exception):
    pass


@transaction.atomic
def open_demo(role: str, visitor):
    """The user to sign in as. A visitor who switches role stays with their own copies."""
    space = demo_space(visitor.get_username())
    if not space:
        _delete_old()
        space = secrets.token_hex(8)
        users = get_user_model().objects
        users.create_user(_name(space, "admin"), first_name="Demo", last_name="Admin", is_staff=True)
        for person, mobile in ORIGINALS.items():
            original = Worker.objects.select_related("user").filter(user__username=mobile).first()
            if not original:
                raise DemoError("The demo is not ready. Run setup_demo first")
            _copy_worker(original, _name(space, person))
    return get_user_model().objects.get(username=_name(space, role))


def role_of(user) -> str | None:
    return user.get_username().rpartition("-")[2] if demo_space(user.get_username()) else None


def shown_mobile(user) -> str:
    """Copies show the number of the dummy person they came from."""
    return ORIGINALS.get(role_of(user), user.get_username())


def _name(space, role):
    return f"{DEMO}{space}-{role}"


def _copy_worker(original, username):
    old = original.user
    user = get_user_model().objects.create_user(username, first_name=old.first_name, last_name=old.last_name)
    worker = Worker.objects.create(user=user, city=original.city, balance=original.balance)
    Payment.objects.bulk_create(_copy(payment, worker=worker) for payment in original.payments.all())
    if hasattr(original, "income_profile"):
        _copy(original.income_profile, worker=worker).save()
    for application in original.applications.order_by("created_at"):
        loan = getattr(application, "loan", None)
        application = _copy(application, worker=worker)
        application.save()
        if loan:
            debits = list(loan.debits.all())
            loan = _copy(loan, worker=worker, application=application)
            loan.save()
            Debit.objects.bulk_create(_copy(debit, loan=loan) for debit in debits)


def _copy(item, **changes):
    item.pk = None
    item._state.adding = True
    for name, value in changes.items():
        setattr(item, name, value)
    return item


def _delete_old():
    admins = get_user_model().objects.filter(username__startswith=DEMO, is_staff=True).order_by("-date_joined")
    too_many = admins.values_list("pk", flat=True)[MOST_VISITORS - 1:]
    old = admins.filter(date_joined__lt=timezone.now() - KEEP) | admins.filter(pk__in=list(too_many))
    for space in [demo_space(user.username) for user in old]:
        get_user_model().objects.filter(username__startswith=_name(space, "")).delete()
        PartnerSettings.objects.filter(space=space).delete()
