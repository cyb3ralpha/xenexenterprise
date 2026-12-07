"""Shared helpers for dashboard views."""
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode

from ..nav import build_nav


def staff_required(view):
    """Only active staff accounts may use the dashboard; others go to the dashboard login page."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated:
            return redirect(f"{reverse('control:login')}?{urlencode({'next': request.get_full_path()})}")
        if not (user.is_active and user.is_staff):
            return forbidden(request)
        if getattr(settings, "REQUIRE_2FA", False) and request.path != reverse("control:two_factor"):
            from ..models import TwoFactor
            if not TwoFactor.objects.filter(user=user, enabled=True).exists():
                messages.info(request, "Please turn on two-factor login to continue using the dashboard.")
                return redirect("control:two_factor")
        try:
            return view(request, *args, **kwargs)
        except PermissionDenied:
            return forbidden(request)
    return wrapper


def require(user, perm):
    if not user.has_perm(perm):
        raise PermissionDenied


def page(request, template, context=None, *, title="", crumbs=None, status=200):
    from ..notifications import collect
    notes = collect(request.user) if request.user.is_authenticated else {"items": [], "count": 0, "counts": {}}
    ctx = {"nav": build_nav(request, notes["counts"]), "page_title": title, "crumbs": crumbs or [],
           "notifications": notes}
    ctx.update(context or {})
    return render(request, template, ctx, status=status)


def forbidden(request, exception=None):
    if request.user.is_authenticated and request.user.is_staff:
        return page(request, "control/403.html", title="No access", status=403)
    if request.user.is_authenticated:
        messages.error(request, "This account isn't allowed to use the dashboard.")
        from django.contrib.auth import logout
        logout(request)
    return redirect("control:login")
