from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views
from .forms import StudentPasswordResetForm

app_name = "academy"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("account/", views.account, name="account"),
    path("orders/", views.orders, name="orders"),
    path("orders/<str:reference>/", views.order, name="order"),
    path("certificates/", views.certificates, name="certificates"),
    path("certificate/<str:code>/", views.certificate, name="certificate"),
    path("checkout/<slug:slug>/", views.checkout, name="checkout"),
    path("course/<slug:slug>/", views.course, name="course"),
    path("course/<slug:slug>/<slug:lesson_slug>/", views.lesson, name="lesson"),
    path("course/<slug:slug>/<slug:lesson_slug>/complete/", views.complete, name="complete"),
    # password reset by email
    path("password-reset/", auth_views.PasswordResetView.as_view(
        template_name="academy/password_reset.html", form_class=StudentPasswordResetForm,
        email_template_name="academy/email/password_reset.txt", subject_template_name="academy/email/password_reset_subject.txt",
        success_url=reverse_lazy("academy:password_reset_done"), extra_context={"nav": "academy"}),
        name="password_reset"),
    path("password-reset/sent/", auth_views.PasswordResetDoneView.as_view(
        template_name="academy/password_reset_done.html", extra_context={"nav": "academy"}), name="password_reset_done"),
    path("password-reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="academy/password_reset_confirm.html", success_url=reverse_lazy("academy:login"),
        extra_context={"nav": "academy"}), name="password_reset_confirm"),
]
