"""Dashboard routes, mounted at /admin/ in xenex/urls.py."""
from django.urls import path

from .views import auth, crud, pages

app_name = "control"

urlpatterns = [
    path("", pages.overview, name="overview"),
    path("login/", auth.login_view, name="login"),
    path("logout/", auth.logout_view, name="logout"),
    path("login/verify/", auth.login_2fa_view, name="login_2fa"),
    path("profile/", auth.profile_view, name="profile"),
    path("profile/two-factor/", auth.two_factor_view, name="two_factor"),
    path("search/", pages.search, name="search"),
    path("analytics/", pages.analytics, name="analytics"),
    path("administrators/", pages.admins, name="admins"),
    path("administrators/new/", pages.admin_edit, name="admin_add"),
    path("administrators/<int:pk>/", pages.admin_edit, name="admin_edit"),
    path("administrators/<int:pk>/password/", pages.admin_password, name="admin_password"),
    path("administrators/<int:pk>/sign-out/", pages.admin_signout, name="admin_signout"),
    path("administrators/<int:pk>/reset-2fa/", pages.admin_reset_2fa, name="admin_reset_2fa"),
    path("roles/", pages.roles, name="roles"),
    path("activity/", pages.audit_log, name="audit"),
    path("media/", pages.media_library, name="media"),
    path("media/upload/", pages.media_upload, name="media_upload"),
    path("media/delete/", pages.media_delete, name="media_delete"),
    path("media/<int:pk>/", pages.media_update, name="media_update"),
    # generic module pages
    path("m/<slug:key>/", crud.list_view, name="list"),
    path("m/<slug:key>/new/", crud.edit_view, name="add"),
    path("m/<slug:key>/export/", crud.export_view, name="export"),
    path("m/<slug:key>/bulk/", crud.bulk_view, name="bulk"),
    path("m/<slug:key>/<int:pk>/", crud.edit_view, name="edit"),
    path("m/<slug:key>/<int:pk>/delete/", crud.delete_view, name="delete"),
    path("m/<slug:key>/<int:pk>/do/<slug:action>/", crud.object_action_view, name="object_action"),
    path("m/<slug:key>/<int:pk>/history/<int:rev>/restore/", crud.restore_view, name="restore"),
]
