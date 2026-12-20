from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import TemplateView

urlpatterns = [
    path("api/", include("credit.urls")),
    path("database/", admin.site.urls),
    re_path(r"^(?!api/|static/|database/).*$", TemplateView.as_view(template_name="index.html")),
]
