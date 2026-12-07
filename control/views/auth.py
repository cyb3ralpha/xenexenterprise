"""Login, logout, profile and password pages, with brute-force protection."""
import hashlib
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST

from .. import audit
from ..forms import LoginForm, ProfileForm, SetPasswordForm
from ..models import LoginAttempt, TwoFactor
from .. import twofactor
from .base import page, staff_required

MAX_FAILURES = 5
LOCK_MINUTES = 15


def _key(username, ip):
    raw = f"{settings.SECRET_KEY}|{(username or '').lower().strip()}|{ip or ''}"
    return hashlib.sha256(raw.encode()).hexdigest()


def _ip_key(ip):
    return hashlib.sha256(f"{settings.SECRET_KEY}|ip|{ip or ''}".encode()).hexdigest()


def locked(username, ip):
    since = timezone.now() - timedelta(minutes=LOCK_MINUTES)
    recent = LoginAttempt.objects.filter(created_at__gte=since)
    return (recent.filter(key=_key(username, ip)).count() >= MAX_FAILURES
            or recent.filter(key=_ip_key(ip)).count() >= MAX_FAILURES * 4)


@sensitive_post_parameters("password")
@csrf_protect
@never_cache
def login_view(request):
    nxt = request.POST.get("next") or request.GET.get("next") or ""
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        nxt = ""
    nxt = nxt or reverse("control:overview")
    if request.user.is_authenticated and request.user.is_staff:
        return redirect(nxt)

    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        username, ip = form.cleaned_data["username"], audit.client_ip(request)
        if locked(username, ip):
            messages.error(request, f"Too many failed attempts. Please wait {LOCK_MINUTES} minutes and try again.")
            audit.record(request, "login_failed", username=username, module="Login", success=False,
                         message="Blocked: too many attempts")
        else:
            user = authenticate(request, username=username, password=form.cleaned_data["password"])
            if user is not None and user.is_active and user.is_staff:
                LoginAttempt.objects.filter(key=_key(username, ip)).delete()
                tf = TwoFactor.objects.filter(user=user, enabled=True).first()
                if tf is not None:  # password OK: now ask for the authenticator code
                    request.session.cycle_key()
                    request.session["xv_2fa"] = {"uid": user.pk, "next": nxt, "at": timezone.now().timestamp()}
                    return redirect("control:login_2fa")
                login(request, user)
                audit.record(request, "login", module="Login")
                return redirect(nxt)
            LoginAttempt.objects.create(key=_key(username, ip))
            LoginAttempt.objects.create(key=_ip_key(ip))
            audit.record(request, "login_failed", username=username, module="Login", success=False)
            messages.error(request, "Incorrect username or password, or this account can't use the dashboard.")
        # occasional cleanup
        LoginAttempt.objects.filter(created_at__lt=timezone.now() - timedelta(days=1)).delete()
    return render(request, "control/login.html", {"form": form, "next": nxt})


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        audit.record(request, "logout", module="Login")
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("control:login")


@staff_required
@sensitive_post_parameters("password1", "password2")
def profile_view(request):
    profile = ProfileForm(request.POST if request.POST.get("form") == "profile" else None, instance=request.user)
    pw = SetPasswordForm(request.user, request.POST if request.POST.get("form") == "password" else None)
    if request.method == "POST":
        if request.POST.get("form") == "profile" and profile.is_valid():
            profile.save()
            audit.record(request, "update", obj=request.user, module="Profile", message="Updated own profile")
            messages.success(request, "Profile saved.")
            return redirect("control:profile")
        if request.POST.get("form") == "password" and pw.is_valid():
            request.user.set_password(pw.cleaned_data["password1"])
            request.user.save()
            update_session_auth_hash(request, request.user)
            audit.record(request, "update", obj=request.user, module="Profile", message="Changed own password")
            messages.success(request, "Password changed.")
            return redirect("control:profile")
    from ..roles import role_of
    return page(request, "control/profile.html", {"profile_form": profile, "password_form": pw,
                                                  "role": role_of(request.user),
                                                  "two_factor_on": TwoFactor.objects.filter(user=request.user, enabled=True).exists()},
                title="My profile", crumbs=[("My profile", None)])


TWO_FA_MINUTES = 5


@csrf_protect
@never_cache
def login_2fa_view(request):
    """Second step of login for accounts with two-factor turned on."""
    from django.contrib.auth import get_user_model
    pending = request.session.get("xv_2fa") or {}
    fresh = pending and timezone.now().timestamp() - pending.get("at", 0) < TWO_FA_MINUTES * 60
    user = get_user_model().objects.filter(pk=pending.get("uid"), is_active=True, is_staff=True).first() if fresh else None
    tf = TwoFactor.objects.filter(user=user, enabled=True).first() if user else None
    if tf is None:
        request.session.pop("xv_2fa", None)
        messages.error(request, "Your sign-in timed out. Please enter your password again.")
        return redirect("control:login")

    ip = audit.client_ip(request)
    if request.method == "POST":
        code = request.POST.get("code", "").strip()
        if locked(user.get_username(), ip):
            messages.error(request, f"Too many failed attempts. Please wait {LOCK_MINUTES} minutes and try again.")
        else:
            step = twofactor.verify(tf.secret, code, tf.last_used_step)
            remaining = None if step else twofactor.use_recovery_code(tf.recovery_codes, code)
            if step or remaining is not None:
                if step:
                    tf.last_used_step = step
                else:
                    tf.recovery_codes = remaining
                tf.save(update_fields=["last_used_step", "recovery_codes"])
                request.session.pop("xv_2fa", None)
                login(request, user, backend="django.contrib.auth.backends.ModelBackend")
                audit.record(request, "login", module="Login",
                             message="Two-factor login" + ("" if step else " (recovery code used)"))
                if not step:
                    left = len([h for h in tf.recovery_codes.splitlines() if h])
                    messages.warning(request, f"You signed in with a recovery code. {left} recovery code(s) left.")
                return redirect(pending.get("next") or reverse("control:overview"))
            LoginAttempt.objects.create(key=_key(user.get_username(), ip))
            audit.record(request, "login_failed", user=None, username=user.get_username(), module="Login",
                         success=False, message="Wrong two-factor code")
            messages.error(request, "That code didn't work. Check your authenticator app and try again.")
    return render(request, "control/login_2fa.html", {"username": user.get_username()})


@staff_required
@sensitive_post_parameters("password")
def two_factor_view(request):
    """Turn two-factor login on or off for your own account."""
    tf = TwoFactor.objects.filter(user=request.user).first()
    enabled = bool(tf and tf.enabled)
    codes = None
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "enable" and not enabled:
            secret = request.session.get("xv_2fa_setup")
            step = twofactor.verify(secret, request.POST.get("code")) if secret else None
            if step:
                codes, hashes = twofactor.new_recovery_codes()
                TwoFactor.objects.update_or_create(user=request.user, defaults={
                    "secret": secret, "enabled": True, "recovery_codes": hashes, "last_used_step": step})
                request.session.pop("xv_2fa_setup", None)
                audit.record(request, "settings", obj=request.user, module="Profile", message="Turned on two-factor login")
                messages.success(request, "Two-factor login is on. Save your recovery codes now: they are shown only once.")
                enabled = True
            else:
                messages.error(request, "That code didn't match. Make sure your phone's clock is correct and try again.")
        elif action in ("disable", "regenerate") and enabled:
            pw_ok = request.user.check_password(request.POST.get("password", ""))
            code_ok = twofactor.verify(tf.secret, request.POST.get("code"), tf.last_used_step)
            if not (pw_ok and code_ok):
                messages.error(request, "Enter your password and a current code from your authenticator app.")
            elif action == "disable":
                tf.delete()
                audit.record(request, "settings", obj=request.user, module="Profile", message="Turned off two-factor login")
                messages.success(request, "Two-factor login is off.")
                return redirect("control:two_factor")
            else:
                codes, tf.recovery_codes = twofactor.new_recovery_codes()
                tf.last_used_step = code_ok
                tf.save(update_fields=["recovery_codes", "last_used_step"])
                audit.record(request, "settings", obj=request.user, module="Profile", message="New recovery codes")
                messages.success(request, "New recovery codes created. The old ones no longer work.")

    ctx = {"enabled": enabled, "codes": codes,
           "codes_left": len([h for h in tf.recovery_codes.splitlines() if h]) if enabled and tf else 0}
    if not enabled:
        secret = request.session.get("xv_2fa_setup") or twofactor.new_secret()
        request.session["xv_2fa_setup"] = secret
        uri = twofactor.provisioning_uri(secret, request.user.get_username())
        ctx.update({"secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)),
                    "qr": twofactor.qr_svg(uri)})
    return page(request, "control/two_factor.html", ctx, title="Two-factor login",
                crumbs=[("My profile", reverse("control:profile")), ("Two-factor login", None)])
