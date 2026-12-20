from django.urls import path

from credit import views

urlpatterns = [
    path("session", views.SessionView.as_view()),
    path("session/login", views.LoginView.as_view()),
    path("session/demo", views.DemoView.as_view()),
    path("session/signup", views.SignUpView.as_view()),
    path("session/logout", views.LogoutView.as_view()),

    path("worker", views.WorkerView.as_view()),
    path("worker/statements", views.WorkerStatementView.as_view()),
    path("worker/plans", views.WorkerPlanView.as_view()),
    path("worker/income", views.WorkerIncomeView.as_view()),
    path("worker/applications", views.WorkerApplicationView.as_view()),
    path("worker/autopay", views.WorkerAutoPayView.as_view()),
    path("worker/skip", views.WorkerSkipView.as_view()),
    path("worker/payments", views.WorkerPaymentView.as_view()),
    path("worker/demo-stage", views.WorkerDemoStageView.as_view()),
    path("worker/demo-week", views.WorkerDemoWeekView.as_view()),
    path("worker/questions", views.WorkerQuestionView.as_view()),

    path("admin/overview", views.OverviewView.as_view()),
    path("admin/workers", views.WorkerListView.as_view()),
    path("admin/workers/<int:worker_id>", views.WorkerDetailView.as_view()),
    path("admin/workers/<int:worker_id>/days", views.WorkerDaysView.as_view()),
    path("admin/workers/<int:worker_id>/simulation", views.WorkerSimulationView.as_view()),
    path("admin/workers/<int:worker_id>/risk", views.WorkerRiskView.as_view()),
    path("admin/feedback", views.FeedbackView.as_view()),
    path("admin/decisions/<int:debit_id>/review", views.ReviewView.as_view()),
    path("admin/partners", views.PartnerSettingsView.as_view()),
    path("admin/proof", views.ProofView.as_view()),
    path("admin/versions", views.VersionsView.as_view()),
    path("admin/versions/<str:version>/data", views.VersionDataView.as_view()),
]
