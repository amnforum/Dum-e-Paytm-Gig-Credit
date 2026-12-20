"""Create the dummy accounts. Run: python manage.py setup_demo

Running it again starts both dummy people afresh. Accounts opened on the sign-up page are kept, unless you add --all.
These logins are only for your own computer.
"""

from datetime import date

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from credit import services
from credit.models import PartnerSettings
from engine.partners import Scenario, dummy_history

PASSWORD = "Kamai@2026"
ADMIN_MOBILE = "9000000000"

# Name, mobile, city, kind of work, which generated history, loan to ask for, days already passed
WORKERS = [
    ("Rahul Kumar", "9000000001", "Bengaluru", "Delivery and rides", 11, 0, 0),
    ("Sahana Rao", "9000000002", "Bengaluru", "Creator", 1, 30000, 60),
]


class Command(BaseCommand):
    help = "Create the dummy admin, Rahul who rides every day, and Sahana who is an influencer."

    def add_arguments(self, parser):
        parser.add_argument("--all", action="store_true", help="Also delete the accounts opened on the sign-up page")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Dummy accounts are only for local use")
        dummy = Q(username__in=[ADMIN_MOBILE, *(mobile for _, mobile, *_ in WORKERS)])
        users = get_user_model().objects
        users.filter(Q(worker__isnull=False) | dummy if options["all"] else dummy).delete()
        users.create_superuser(ADMIN_MOBILE, password=PASSWORD, first_name="Portal", last_name="Admin")
        PartnerSettings.objects.all().delete()
        for name, mobile, city, work_type, number, amount, days in WORKERS:
            worker = services.create_worker(name, mobile, PASSWORD, city)
            services.add_history(worker, dummy_history(work_type, number, date.today()), "Paytm", bank_confirmed=True)
            if not amount:
                continue
            profile = services.check_income(worker)
            decision = services.apply_for_loan(worker, amount).decision
            services.pass_days(worker, Scenario.NORMAL, days)
            self.stdout.write(f"{name}: limit {profile.safe_limit}, asked for {amount}, {decision}")
        self.stdout.write(self.style.SUCCESS("Dummy accounts are ready. The logins are listed in setup_demo.py."))
