"""Project URL configuration."""
from django.urls import include, path, re_path
from django.views.generic import RedirectView

from core import views as core_views

urlpatterns = [
    path("admin/", include("control.urls")),  # Xenex admin dashboard
    path("academy/", include("academy.urls")),  # Xenex Academy student portal
    path("favicon.ico", RedirectView.as_view(url="/static/icons/favicon.ico", permanent=True)),
    re_path(r"^dashboard/(?P<rest>.*)$", RedirectView.as_view(url="/admin/%(rest)s", permanent=False, query_string=True)),
    re_path(r"^media/(?P<path>.+)$", core_views.media, name="media"),
    path("", include("core.urls")),
]

handler404 = "core.views.not_found"
handler500 = "core.views.server_error"
