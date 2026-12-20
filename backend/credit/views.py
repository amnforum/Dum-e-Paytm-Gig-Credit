"""API for the worker portal and the admin portal. Business rules live in services.py."""


from django.contrib.auth import authenticate, login, logout
from django.db.models import F, Sum
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, BasePermission, IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView, exception_handler

from credit import demo, serializers, services
from credit.models import Debit, Loan, LoanApplication, PartnerSettings, Worker
from engine import registry
from engine.forecast import WEEK

RECENT_APPLICATIONS = 8


def handle_error(error, context):
    """Send every expected problem as one plain sentence in `detail`."""
    if isinstance(error, services.JourneyError):
        return Response({"detail": str(error)}, status=400)
    response = exception_handler(error, context)
    if isinstance(error, ValidationError):
        response.data = {"detail": _first_message(error.detail)}
    return response


def _first_message(detail) -> str:
    while isinstance(detail, (dict, list)):
        detail = next(iter(detail.values())) if isinstance(detail, dict) else detail[0]
    return str(detail)


def _read(serializer_class, request) -> dict:
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


# Login

@method_decorator(ensure_csrf_cookie, name="dispatch")
class SessionView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"user": serializers.describe_user(request.user)})


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        details = _read(serializers.LoginSerializer, request)
        user = authenticate(request, username=details["mobile"], password=details["password"])
        if not user:
            raise ValidationError("Wrong mobile number or password")
        login(request, user)
        return Response({"user": serializers.describe_user(user)})


@method_decorator(csrf_protect, name="dispatch")
class SignUpView(LoginView):
    """Anyone can open an account, and then bring a statement from any bank or UPI app."""

    def post(self, request):
        worker = services.create_worker(**_read(serializers.NewWorkerSerializer, request))
        login(request, worker.user)
        return Response({"user": serializers.describe_user(worker.user)}, status=201)


class DemoView(LoginView):
    """Sign in as a dummy person or the demo admin, without a password."""

    def post(self, request):
        try:
            user = demo.open_demo(_read(serializers.DemoSerializer, request)["role"], request.user)
        except demo.DemoError as error:
            raise ValidationError(str(error)) from error
        login(request, user)
        return Response({"user": serializers.describe_user(user)})


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({"user": None})


# Worker portal

class IsWorker(BasePermission):
    def has_permission(self, request, view):
        return hasattr(request.user, "worker")


class WorkerView(APIView):
    """The worker's credit page. Every other worker view changes something and then shows this page again."""

    permission_classes = [IsWorker]

    def get(self, request):
        return self.show(request)

    def show(self, request):
        worker = Worker.objects.select_related("user").get(user=request.user)
        return Response(serializers.describe_worker(worker))


class WorkerAction(WorkerView):
    http_method_names = ["post", "delete"]


class WorkerStatementView(WorkerAction):
    """Add a statement from any bank or UPI app, or delete everything that was shared."""

    parser_classes = [MultiPartParser, JSONParser]

    def post(self, request):
        services.upload_statement(request.user.worker, _read(serializers.StatementSerializer, request)["file"].read())
        return self.show(request)

    def delete(self, request):
        services.delete_history(request.user.worker)
        return self.show(request)


class WorkerIncomeView(WorkerAction):
    def post(self, request):
        _read(serializers.ConsentSerializer, request)
        services.check_income(request.user.worker)
        return self.show(request)


class WorkerApplicationView(WorkerAction):
    def post(self, request):
        amount = _read(serializers.AmountSerializer, request)["amount"]
        application = services.apply_for_loan(request.user.worker, amount)
        return Response({"application": serializers.ApplicationSerializer(application).data,
                         "worker": self.show(request).data})


class WorkerPlanView(WorkerAction):
    """Show what one loan amount would be like, before the worker applies."""

    def post(self, request):
        amount = _read(serializers.AmountSerializer, request)["amount"]
        return Response(services.try_amount(request.user.worker, amount))


class WorkerAutoPayView(WorkerAction):
    def post(self, request):
        services.switch_autopay(request.user.worker, _read(serializers.AutoPaySerializer, request)["on"])
        return self.show(request)


class WorkerSkipView(WorkerAction):
    def post(self, request):
        services.skip_week(request.user.worker)
        return self.show(request)


class WorkerPaymentView(WorkerAction):
    def post(self, request):
        services.pay_now(request.user.worker, _read(serializers.AmountSerializer, request)["amount"])
        return self.show(request)


class IsDemoWorker(IsWorker):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and demo.role_of(request.user) is not None


class WorkerDemoWeekView(WorkerAction):
    """Let a visitor see the next week of their own copy, without going to the admin portal."""

    permission_classes = [IsDemoWorker]
    http_method_names = ["post"]

    def post(self, request):
        services.pass_days(request.user.worker, _read(serializers.DemoWeekSerializer, request)["scenario"], WEEK)
        return self.show(request)


class WorkerDemoStageView(WorkerDemoWeekView):
    """Jump to one part of Rahul's story."""

    def post(self, request):
        if demo.role_of(request.user) != "rahul":
            raise ValidationError("Only Rahul's story has steps")
        demo.show_stage(request.user, _read(serializers.DemoStageSerializer, request)["stage"])
        return self.show(request)


class WorkerQuestionView(WorkerAction):
    """Explain the latest weekly payment."""

    def post(self, request):
        text = _read(serializers.TextSerializer, request)["text"]
        loan = request.user.worker.current_loan
        debit = loan and loan.debits.last()
        if not debit:
            raise ValidationError("Ask after your first weekly payment")
        return Response(services.assistant().answer(text, serializers.DebitSerializer(debit).data))


# Admin portal

class AdminView(APIView):
    """Every query starts from the workers this admin may see."""

    permission_classes = [IsAdminUser]

    def workers(self):
        return Worker.objects.visible_to(self.request.user).select_related("user", "income_profile")


class OverviewView(AdminView):
    def get(self, request):
        workers = self.workers()
        loans = Loan.objects.filter(worker__in=workers)
        totals = loans.aggregate(lent=Sum("amount"), collected=Sum(F("due") - F("remaining")),
                                 remaining=Sum("remaining"))
        overdue = sum(loan.remaining for loan in loans.filter(remaining__gt=0) if loan.days_past_due > 30)
        applications = LoanApplication.objects.filter(worker__in=workers).select_related("worker__user")[:RECENT_APPLICATIONS]
        return Response({
            "workers": workers.count(),
            "open_loans": loans.filter(remaining__gt=0).count(),
            "at_risk": overdue / totals["remaining"] if totals["remaining"] else 0,
            **{name: total or 0 for name, total in totals.items()},
            "applications": serializers.ApplicationSerializer(applications, many=True).data,
        })


class WorkerListView(AdminView):
    def get(self, request):
        return Response([serializers.summarise_worker(worker) for worker in self.workers().order_by("id")])


class WorkerDetailView(AdminView):
    def get(self, request, worker_id):
        return self.show(worker_id)

    def find(self, worker_id):
        return get_object_or_404(self.workers(), pk=worker_id)

    def show(self, worker_id):
        return Response(serializers.describe_worker_for_admin(self.find(worker_id)))


class WorkerDaysView(WorkerDetailView):
    """Let days pass, to show what happens next."""

    http_method_names = ["post"]

    def post(self, request, worker_id):
        services.pass_days(self.find(worker_id), **_read(serializers.PassDaysSerializer, request))
        return self.show(worker_id)


class WorkerSimulationView(WorkerDetailView):
    """Run this person's loan in every possible future. Nothing is saved."""

    http_method_names = ["post"]

    def post(self, request, worker_id):
        amount = _read(serializers.AmountSerializer, request)["amount"]
        return Response(services.simulate(self.find(worker_id), amount))


class WorkerRiskView(WorkerDetailView):
    """Credit risk of this person. Workers never see it."""

    http_method_names = ["get"]

    def get(self, request, worker_id):
        return Response(services.assess_risk(self.find(worker_id)))


class FeedbackView(AdminView):
    def get(self, request):
        return Response(services.feedback(self.workers()))


class ReviewView(AdminView):
    """A person says if one weekly decision was right. It never changes the payment."""

    def put(self, request, debit_id):
        debit = get_object_or_404(
            Debit.objects.filter(loan__worker__in=self.workers()).exclude(
                status__in=(Debit.Status.ANNOUNCED, Debit.Status.WAITING)), pk=debit_id)
        services.review_decision(debit, _read(serializers.ReviewSerializer, request)["verdict"], request.user)
        return Response(services.feedback(self.workers()))


class PartnerSettingsView(AdminView):
    def get(self, request):
        return Response(serializers.PartnerSettingsSerializer(PartnerSettings.current(request.user)).data)

    def put(self, request):
        serializer = serializers.PartnerSettingsSerializer(PartnerSettings.current(request.user), data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ProofView(AdminView):
    def get(self, request):
        version = registry.live_version()
        return Response(registry.read(version, "test") | {
            "version": version, "published": registry.read(version, "data")["published"]})


class VersionsView(AdminView):
    """Saved training runs, only to look at. The Model Studio makes and changes them."""

    def get(self, request):
        return Response({"live": registry.live_version(),
                         "versions": [registry.read(version) for version in registry.versions()]})


class VersionDataView(AdminView):
    def get(self, request, version):
        if version not in registry.versions():
            raise NotFound("This version does not exist")
        return Response(registry.read(version, "data"))
