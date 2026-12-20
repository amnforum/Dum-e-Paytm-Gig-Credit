"""Checks for the rules that must never break. Run: python manage.py test"""

import io
import tempfile
import zipfile
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

import numpy as np
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase, TestCase
from fastapi.testclient import TestClient

from credit import demo, services
from credit.management.commands.setup_demo import PASSWORD
from credit.models import DEMO, Loan, Worker
from engine import registry
from engine.assistant import Assistant
from engine.care import next_step
from engine.forecast import EarningPattern
from engine.lending import CONTRACT, LoanDesigner, choose_debit
from engine.neural_loan import KEPT_DAYS, WEIGHTS, NeuralLoan
from engine.partners import dummy_history
from engine.portfolio import PortfolioError, PortfolioSigner, verify_portfolio
from engine.registry import live_models
from engine.statement import Transaction, merge, read_file, read_history
from engine.workers import Budget
from engine.settings import FULL, QUICK
from studio.app import PUBLIC_MINUTES, PUBLIC_NOTE, app, only_admin

TODAY = date(2026, 12, 20)
RIDER = 1  # A dummy rider who can get a loan


def day(number):
    return TODAY - timedelta(days=number)


class EngineRules(SimpleTestCase):
    def test_no_debit_ever_breaks_the_contract(self):
        """Holds for the simple rule, and for a Neural Loan with any weights, even random ones."""
        rng = np.random.default_rng(0)
        income, balance, remaining, low, most = (
            rng.uniform(0, top, 20_000) for top in (40_000, 90_000, 60_000, 50_000, 15_000))
        living = rng.uniform(200, 900, 20_000)
        pattern = EarningPattern(daily_income=800, payout_gap=rng.uniform(1, 45, 20_000))
        random_ai = NeuralLoan(rng.normal(0, 5, (20_000, WEIGHTS)), CONTRACT.max_share)
        for choose in (choose_debit, random_ai.choose_debit):
            debit = choose(income, balance, 60_000, remaining, rng.integers(-50, 182, 20_000), pattern, low, living, most)
            self.assertTrue((debit >= 0).all())
            self.assertTrue((debit <= income * CONTRACT.max_share).all())
            self.assertTrue((debit <= np.minimum(remaining, most)).all())
            self.assertTrue((debit <= np.maximum(balance - KEPT_DAYS * living, 0)).all(), "living money must stay")

    def test_new_users_start_small(self):
        steady = np.full(180, 1_000.0)
        limit = lambda days: LoanDesigner(live_models(), steady[:days], Budget(450, 5, 0.1), 3_000).safe_limit()
        self.assertEqual(limit(30), 0)
        self.assertGreater(limit(60), 0)
        self.assertGreater(limit(180), limit(60))

    def test_care_grows_only_with_missed_weeks(self):
        step = lambda **facts: next_step(**{"missed_weeks": 0, "autopay_on": True, "days_without_income": 0,
                                            "payout_gap": 1, "is_overdue": False} | facts)
        self.assertEqual(step(), "on_track")
        self.assertEqual(step(missed_weeks=1), "reminder")
        self.assertEqual(step(autopay_on=False), "pay_link")
        self.assertEqual(step(missed_weeks=4, autopay_on=False), "call")
        self.assertEqual(step(missed_weeks=13), "lender")
        self.assertEqual(step(days_without_income=20), "income_missing")
        self.assertEqual(step(days_without_income=20, payout_gap=30), "on_track", "creators are paid once a month")

    def test_a_portfolio_cannot_be_changed(self):
        signer = PortfolioSigner("first secret")
        signed = signer.sign({"safe_limit": 9_000})
        self.assertEqual(verify_portfolio(signed, signer.public_key), {"safe_limit": 9_000})
        for fake in (signed[:-6] + "AAAAAA", PortfolioSigner("other").sign({"safe_limit": 90_000})):
            with self.assertRaises(PortfolioError):
                verify_portfolio(fake, signer.public_key)

    def test_assistant_rejects_invented_numbers(self):
        assistant = Assistant()
        debit = {"income": 900, "amount": 90, "remaining": 5000, "reason": "steady"}
        with mock.patch.object(assistant, "_ask_openai", return_value={"en": "We took 450.", "hi": "हमने 450 लिए।"}):
            self.assertNotIn("450", assistant.answer("why?", debit)["en"])
        with mock.patch.object(assistant, "_ask_openai", return_value={"en": "A normal week.", "hi": "yeh normal hafta tha"}):
            self.assertNotIn("hafta", assistant.answer("why?", debit)["hi"], "Hindi must be in Hindi letters")


class ModelStudio(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(app.dependency_overrides.clear)
        versions = Path(folder.name)
        self.enterContext(mock.patch.multiple(registry, VERSIONS=versions, LIVE_FILE=versions / "live.txt",
                                                load_models=mock.Mock()))
        self.studio = TestClient(app, base_url="http://localhost")

    def test_only_an_admin_can_open_it(self):
        visitor = io.BytesIO(b'{"user": {"is_admin": false}}')
        with mock.patch("studio.app.urlopen", return_value=visitor):
            self.assertEqual(self.studio.get("/versions").status_code, 403)

    def test_only_a_version_that_passed_every_check_goes_live(self):
        app.dependency_overrides[only_admin] = lambda: "Test Admin"
        for passed, status in ((False, 409), (True, 200)):
            version = registry.new_version()
            registry.write(version, {"status": "done", "can_go_live": passed})
            self.assertEqual(self.studio.post(f"/versions/{version}/live", json={"reason": "Good results"}).status_code, status)
        self.assertEqual(registry.live_version(), version)
        self.assertEqual(registry.read(version)["approval"]["by"], "Test Admin")
        self.assertEqual(self.studio.post(f"/versions/{version}/live", json={}).status_code, 422, "a person must say why")
        self.assertEqual(self.studio.delete(f"/versions/{version}").status_code, 400)

    def test_the_website_allows_only_small_runs(self):
        app.dependency_overrides[only_admin] = lambda: "Demo Admin"
        version = registry.new_version()
        registry.write(version, {"status": "done", "can_go_live": True, "note": ""})
        start = lambda settings: self.studio.post("/versions", json={"settings": settings.model_dump(), "note": "anything"})
        with mock.patch("studio.app.PUBLIC_HOST", "localhost"), \
                mock.patch("studio.app.runner.start", return_value=version) as started:
            self.assertEqual(start(FULL).status_code, 400)
            self.assertEqual(start(QUICK).status_code, 201)
            started.assert_called_once_with(QUICK, PUBLIC_NOTE, PUBLIC_MINUTES)
            registry.write(version, {"status": "done", "can_go_live": True, "note": PUBLIC_NOTE})
            self.assertEqual(start(QUICK).status_code, 429, "the next run must wait")
            self.assertEqual(self.studio.post(f"/versions/{version}/live", json={"reason": "Good results"}).status_code, 403)
            self.assertEqual(self.studio.delete(f"/versions/{version}").status_code, 403)


class ReadingStatements(SimpleTestCase):
    def test_only_real_work_income_is_counted(self):
        items = [Transaction(day(n), "BUNDL TECHNOLOGIES PVT LTD", "PAYOUT", 1_000) for n in (1, 8, 15, 22)]
        items += [
            Transaction(day(2), "VIKAS M", "", -9_000), Transaction(day(1), "VIKAS M", "", 9_000),
            Transaction(day(3), "ROHIT P", "SWIGGY PAYOUT", 6_000), Transaction(day(4), "SUNITA K", "", 1_500),
            Transaction(day(5), "QUICK LOANS PVT LTD", "", 20_000), Transaction(day(6), "FLIPMART PVT LTD", "REFUND", 800),
            Transaction(day(7), "UBER INDIA SYSTEMS PVT LTD", "", 120), Transaction(day(9), "QUICK LOANS PVT LTD", "", -2_000),
        ]
        reading = read_history(items, owner="Test Person")
        self.assertEqual(reading.by_source, {"Swiggy": 4_000})
        self.assertEqual(reading.work_type, "Delivery and rides")
        self.assertEqual(reading.other_loans, 2_000)
        self.assertEqual({item["reason"] for item in reading.ignored}, {
            "Money went out and came back", "Note says payout, sender is a person", "Personal transfer",
            "Loan or bank credit", "Refund or cashback", "Too few payments to be work"})

    def test_bank_statement_with_everything_in_one_column(self):
        text = ("Account Statement,,,,\nName: Test Person,,,,\n"
                "Txn Date,Narration,Withdrawal Amt.,Deposit Amt.,Closing Balance\n"
                '01/12/26,UPI/CR/534512345678/BUNDL TECHNOLOGIES/HDFC/x@hdfc/weekly,,"4,250.00","10,250.00"\n'
                "02/12/26,UPI-SRI BALAJI KIRANA-kirana@ybl-YESB0000001-534512345679-food,300.00,,9950.00\n"
                '03/12/26,UPI/CR/534512345680/ROHIT P/SBIN/r@sbi/BUNDL TECHNOLOGIES,,"9,000.00","18,950.00"\n')
        payout, food, friend = read_file(text.encode())
        self.assertEqual((payout.date, payout.party, payout.amount, payout.balance, payout.reference),
                         (date(2026, 12, 1), "BUNDL TECHNOLOGIES", 4250, 10250, "534512345678"))
        self.assertEqual((food.party, food.amount), ("SRI BALAJI KIRANA", -300))
        self.assertEqual(friend.party, "ROHIT P", "a name typed in the note is not the sender")

    def test_upi_app_excel(self):
        sheet = ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{}</sheetData></worksheet>')
        row = lambda *cells: "<row>" + "".join(
            f'<c r="{chr(65 + i)}1" t="inlineStr"><is><t>{cell}</t></is></c>' for i, cell in enumerate(cells)) + "</row>"
        file = io.BytesIO()
        with zipfile.ZipFile(file, "w") as book:
            book.writestr("xl/worksheets/sheet1.xml", sheet.format(
                row("Date", "Transaction Details", "Type", "Amount", "UPI Ref No.")
                + row("05 Dec 2026", "Received from UPWORK", "CREDIT", "₹12,000", "534512345681")
                + row("06 Dec 2026", "Paid to City Rentals", "DEBIT", "₹5,000", "534512345682")))
        self.assertEqual([(item.party, item.amount) for item in read_file(file.getvalue())],
                         [("UPWORK", 12_000), ("City Rentals", -5_000)])

    def test_one_payment_in_two_files_is_counted_once(self):
        bank = [Transaction(day(1), "SWIGGY", "", 900, reference="1"), Transaction(day(1), "SWIGGY", "", 900)]
        app = [Transaction(day(1), "Swiggy Ltd", "", 900, reference="1"), Transaction(day(2), "Swiggy Ltd", "", 700)]
        self.assertEqual([item.amount for item in merge(bank, app)], [700])


class LoanJourney(TestCase):
    def setUp(self):
        cache.clear()
        self.worker = services.create_worker("Test Worker", "9111111111", PASSWORD, "Pune")
        services.add_history(self.worker, dummy_history("Delivery and rides", RIDER, TODAY), "Paytm", bank_confirmed=True)
        services.get_user_model().objects.create_superuser("9222222222", password=PASSWORD)
        self.phone, self.admin = self.sign_in("9111111111"), self.sign_in("9222222222")

    def sign_in(self, mobile):
        client = Client()
        self.assertEqual(self.send(client, "session/login", mobile=mobile, password=PASSWORD).status_code, 200)
        return client

    def send(self, client, path, **body):
        return client.post(f"/api/{path}", body, content_type="application/json")

    def me(self, path="", **body):
        response = self.send(self.phone, f"worker/{path}", **body) if path else self.phone.get("/api/worker")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def borrow(self, amount=8_000):
        self.me("income", consent=True)
        return self.me("applications", amount=amount)["application"]

    def pass_days(self, days, scenario="normal"):
        response = self.send(self.admin, f"admin/workers/{self.worker.id}/days", scenario=scenario, days=days)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_weekly_debits_repay_the_loan_and_a_new_one_can_start(self):
        self.assertEqual(self.borrow()["decision"], "approved")
        risk = self.admin.get(f"/api/admin/workers/{self.worker.id}/risk").json()
        self.assertEqual((risk["account_status"], risk["exposure"]), ("Standard", Loan.objects.get().due))
        self.assertTrue(risk["within_policy"], "a loan inside the limit starts inside the risk policy")
        self.assertNotIn("default_chance", self.me()["profile"] or {}, "workers never see the risk grade")
        weeks = 0
        while Loan.objects.get().remaining and weeks < 40:
            self.pass_days(7)
            weeks += 1
        worker = self.me()
        self.assertEqual(worker["stage"], "repaid")
        paid = sum(item["amount"] for item in worker["debits"] if item["status"] == "paid")
        self.assertEqual(paid, worker["loan"]["due"])
        paid_weeks, asked_weeks = self.me("income", consent=True)["profile"]["lender_sees"]["weeks_paid_on_time"].split(" of ")
        self.assertEqual(paid_weeks, asked_weeks)

    def test_reviews_change_the_next_training_run_but_not_the_loan(self):
        self.borrow(self.me("income", consent=True)["profile"]["safe_limit"])
        self.pass_days(35)
        self.pass_days(7)
        before, start = self.me()["loan"], self.admin.get("/api/admin/feedback").json()
        self.assertFalse(start["next_run"]["is_ready"])
        self.assertGreater(start["live"]["forecast_error"]["count"], 0)
        for decision in start["decisions"]:
            after = self.admin.put(f"/api/admin/decisions/{decision['id']}/review", {"verdict": "too_high"},
                                   content_type="application/json").json()
        self.assertEqual(after["live"]["agreed"], {"value": 0, "count": len(start["decisions"])})
        self.assertTrue(after["next_run"]["is_ready"])
        self.assertGreater(after["next_run"]["new"], after["next_run"]["now"], "too high means: take less next time")
        self.assertEqual(self.me()["loan"], before)

    def test_amount_is_announced_a_day_before_and_can_be_skipped_twice(self):
        self.borrow()
        self.pass_days(6)
        before = self.me()
        self.assertEqual(before["debits"][-1]["status"], "announced")
        self.assertEqual(self.me("skip")["debits"][-1]["status"], "skipped")
        self.pass_days(1)
        after = self.me()
        self.assertEqual(after["loan"]["remaining"], before["loan"]["remaining"])
        self.assertEqual((after["loan"]["skips_left"], after["loan"]["missed_weeks"]), (1, 0))

    def test_no_income_means_no_debit_and_no_blame(self):
        self.borrow()
        self.pass_days(7)
        self.pass_days(14, "income_stops")
        worker = self.me()
        self.assertEqual(worker["debits"][-1]["amount"], 0)
        self.assertEqual(worker["loan"]["missed_weeks"], 0)

    def test_empty_account_fails_once_and_the_amount_is_worked_out_again(self):
        self.borrow()
        self.pass_days(7, "empty_account")
        failed = self.me()
        self.assertEqual((failed["debits"][-1]["reason"], failed["loan"]["care_step"]), ("low_balance", "reminder"))
        self.pass_days(7, "good_week")
        self.assertEqual(self.me()["loan"]["care_step"], "on_track")

    def test_bank_failure_is_never_the_workers_fault(self):
        self.borrow()
        self.admin.put("/api/admin/partners", {"lender_mode": "automatic", "bank_works": False},
                       content_type="application/json")
        self.pass_days(14)
        worker = self.me()
        self.assertEqual((worker["debits"][-2]["reason"], worker["loan"]["missed_weeks"]), ("bank_failed", 0))

    def test_cancelled_autopay_moves_to_pay_links_then_a_call(self):
        self.borrow()
        self.assertEqual(self.me("autopay", on=False)["loan"]["care_step"], "pay_link")
        self.pass_days(7)
        waiting = self.me()["debits"][-1]
        self.assertEqual(waiting["status"], "waiting")
        paid = self.me("payments", amount=waiting["amount"])
        self.assertEqual(paid["debits"][-1]["status"], "paid_by_worker")
        self.pass_days(35)
        self.assertEqual(self.me()["loan"]["care_step"], "call")
        self.assertEqual(self.admin.get(f"/api/admin/workers/{self.worker.id}/risk").json()["account_status"], "SMA-0")
        self.me("autopay", on=True)
        self.pass_days(14)
        self.assertEqual(self.me()["loan"]["care_step"], "on_track")

    def test_uploaded_file_builds_a_portfolio_but_needs_the_bank_for_a_loan(self):
        new = Client()
        details = {"name": "New Person", "mobile": "9333333333", "city": "Delhi", "password": PASSWORD}
        self.assertEqual(self.send(new, "session/signup", **details).status_code, 201)
        self.assertEqual(self.send(Client(), "session/signup", **details).json(),
                         {"detail": "This mobile number already has an account"})
        rows = ["Date,Name,Type,Amount,Balance"] + [
            f"{item.date:%d/%m/%Y},{item.party},{'CREDIT' if item.amount > 0 else 'DEBIT'},{abs(item.amount)},{item.balance}"
            for item in dummy_history("Delivery and rides", RIDER, TODAY)]
        file = SimpleUploadedFile("statement.csv", "\n".join(rows).encode())
        self.assertFalse(new.post("/api/worker/statements", {"file": file}).json()["history"]["bank_confirmed"])
        self.assertGreater(self.send(new, "worker/income", consent=True).json()["profile"]["safe_limit"], 0)
        decision = self.send(new, "worker/applications", amount=4_000).json()["application"]["decision"]
        self.assertEqual(decision, "bank_check_needed")
        self.assertIsNone(new.delete("/api/worker/statements").json()["history"])
        bad = new.post("/api/worker/statements", {"file": SimpleUploadedFile("x.csv", b"hello")})
        self.assertEqual(bad.status_code, 400)

    def test_too_large_loan_gets_a_safe_offer(self):
        application = self.borrow(75_000)
        self.assertEqual(application["decision"], "too_large")
        safe = self.me("plans", amount=application["counter_offer"])
        self.assertTrue(safe["is_safe"])
        self.assertNotIn("network", safe, "the inside of the AI is only for the admin")

    def test_steps_need_consent_and_each_portal_is_private(self):
        self.assertEqual(self.send(self.phone, "worker/income", consent=False).status_code, 400)
        self.assertEqual(self.send(self.phone, "worker/applications", amount=5_000).status_code, 400)
        for path in ("overview", "workers", f"workers/{self.worker.id}", "partners", "proof", "feedback", "versions", "versions/v1/data"):
            self.assertEqual(self.phone.get(f"/api/admin/{path}").status_code, 403)
            self.assertEqual(self.admin.get(f"/api/admin/{path}").status_code, 200)
        self.assertEqual(self.phone.get(f"/api/admin/workers/{self.worker.id}/risk").status_code, 403)
        self.assertEqual(self.admin.get("/api/admin/versions/v0/data").status_code, 404)
        self.assertEqual(Client().get("/api/worker").status_code, 403)

    def test_every_demo_visitor_has_private_copies(self):
        services.create_worker("Rahul Kumar", demo.RAHUL, None, "Pune")
        sahana = services.create_worker("Sahana Rao", demo.SAHANA, None, "Pune")
        services.add_history(sahana, dummy_history("Delivery and rides", RIDER, TODAY), "Paytm", bank_confirmed=True)
        services.check_income(sahana)
        services.apply_for_loan(sahana, 8_000)
        first, second = Client(), Client()
        for visitor in (first, second):
            answer = self.send(visitor, "session/demo", role="admin").json()["user"]
            self.assertEqual((answer["is_admin"], answer["demo_role"]), (True, "admin"))
        people = first.get("/api/admin/workers").json()
        self.assertEqual([person["name"] for person in people], ["Rahul Kumar", "Sahana Rao"])
        self.assertEqual(first.get("/api/admin/overview").json()["open_loans"], 1, "the running loan is copied too")
        copy = people[1]["id"]
        for hidden in (self.worker.id, sahana.id, second.get("/api/admin/workers").json()[1]["id"]):
            self.assertEqual(first.get(f"/api/admin/workers/{hidden}").status_code, 404, "real people stay private")
        self.send(first, f"admin/workers/{copy}/days", scenario="normal", days=7)
        self.assertEqual(sahana.loans.get().days, 0, "the original does not change")
        first.put("/api/admin/partners", {"lender_mode": "offline", "bank_works": False}, content_type="application/json")
        self.assertTrue(second.get("/api/admin/partners").json()["bank_works"])
        self.assertNotIn(copy, [person["id"] for person in self.admin.get("/api/admin/workers").json()])
        self.assertEqual(self.send(first, "session/demo", role="sahana").json()["user"]["name"], "Sahana Rao")
        self.assertEqual(first.get("/api/worker").json()["loan"]["days"], 7, "switching role keeps the same copies")
        self.assertEqual(self.send(first, "worker/demo-week", scenario="normal").json()["loan"]["days"], 14)
        self.assertEqual(self.send(self.phone, "worker/demo-week", scenario="normal").status_code, 403, "only in the demo")
        self.assertEqual(first.get("/api/admin/workers").status_code, 403)
        services.get_user_model().objects.filter(username__startswith=DEMO).update(date_joined="2020-01-01T00:00Z")
        visitor = Client()
        self.send(visitor, "session/demo", role="rahul")
        self.assertEqual(Worker.objects.filter(user__username__startswith=DEMO).count(), 2, "old copies are deleted")
        rahul = Worker.objects.get(user__username=demo.RAHUL)
        services.add_history(rahul, dummy_history("Delivery and rides", RIDER, TODAY), "Paytm", bank_confirmed=True)
        for stage in ("limit", "loan", "connect"):
            self.assertEqual(self.send(visitor, "worker/demo-stage", stage=stage).json()["stage"], stage)
        self.assertFalse(rahul.loans.exists(), "the original does not change")
