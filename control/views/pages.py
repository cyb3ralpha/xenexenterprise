"""Overview, analytics, administrators, roles, audit log and search pages."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST

from core.models import BlogPost, ContactMessage, Course, Enrollment, Service, ServiceInquiry

from .. import audit
from ..forms import AdministratorForm, SetPasswordForm
from ..models import AuditLog
from ..modules import REGISTRY
from ..roles import ROLE_DESCRIPTIONS, ROLES, role_of
from .base import page, require, staff_required

User = get_user_model()


def _link(user, key, query=""):
    m = REGISTRY.get(key)
    if m is None or not m.can(user, "view"):
        return None
    return reverse("control:list", args=[key]) + (f"?{query}" if query else "")


# --------------------------------------------------------------------------- overview

@staff_required
def overview(request):
    """Home screen: what needs doing, a few key numbers and shortcuts. Charts live on the Analytics page."""
    from academy.models import CourseAccess, Order

    u = request.user
    today = timezone.localdate()

    # 1. things waiting for someone (only sections this person can open)
    todo = [
        ("Payments to confirm", Order.objects.filter(status="pending").count(), "Academy course orders",
         "bi-receipt", _link(u, "orders", "status=pending")),
        ("New messages", ContactMessage.objects.filter(status="new").count(), "From the Contact page",
         "bi-chat-left-text", _link(u, "inquiries", "status=new")),
        ("New service requests", ServiceInquiry.objects.filter(status="new").count(), "Clients asking for a quote",
         "bi-clipboard-check", _link(u, "service-inquiries", "status=new")),
        ("Course applications", Enrollment.objects.filter(status="pending").count(), "Classroom batch applications",
         "bi-person-check", _link(u, "enrollments", "status=pending")),
    ]
    todo = [dict(zip(["label", "value", "hint", "icon", "url"], t)) for t in todo if t[4]]
    waiting = sum(t["value"] for t in todo)

    # 2. a few numbers about the website
    glance = [
        ("Services live", Service.objects.filter(status="published").count(), "bi-gear-wide-connected",
         _link(u, "services", "status=published")),
        ("Courses open", Course.objects.filter(status="active").count(), "bi-mortarboard",
         _link(u, "courses", "status=active")),
        ("Academy students", CourseAccess.objects.filter(is_active=True).values("user").distinct().count(),
         "bi-people", _link(u, "students")),
        ("Blog posts", BlogPost.public().count(), "bi-journal-richtext", _link(u, "blog", "status=published")),
    ]
    glance = [dict(zip(["label", "value", "icon", "url"], g)) for g in glance if g[3]]

    # 3. shortcuts for everyday jobs
    quick = [(label, hint, icon, url) for label, hint, icon, url, ok in [
        ("Add a course", "Classroom or online", "bi-mortarboard", reverse("control:add", args=["courses"]),
         u.has_perm("core.add_course")),
        ("Add lessons", "Videos for an online course", "bi-play-btn", reverse("control:add", args=["course-sections"]),
         u.has_perm("academy.add_section")),
        ("Write a blog post", "News, tips and updates", "bi-pencil-square", reverse("control:add", args=["blog"]),
         u.has_perm("core.add_blogpost")),
        ("Add a service", "Shown on the Services page", "bi-gear-wide-connected",
         reverse("control:add", args=["services"]), u.has_perm("core.add_service")),
        ("Show a banner", "A notice on every page", "bi-megaphone", reverse("control:add", args=["announcements"]),
         u.has_perm("core.add_announcement")),
        ("Upload images", "Media library", "bi-images", reverse("control:media"), u.has_perm("core.add_mediaasset")),
        ("Edit website details", "Contact, social links, page texts", "bi-sliders",
         reverse("control:list", args=["website-settings"]), u.has_perm("core.change_sitesettings")),
    ] if ok]

    # 4. latest things people sent through the website
    feed = []
    if u.has_perm("academy.view_order"):
        feed += [("bi-receipt", f"{o.user} ordered {o.course_title}", o.created_at,
                  reverse("control:edit", args=["orders", o.pk]), o.status == "pending")
                 for o in Order.objects.select_related("user").order_by("-created_at")[:5]]
    if u.has_perm("core.view_enrollment"):
        feed += [("bi-person-check", f"{e.full_name} applied for {e.course_name}", e.created_at,
                  reverse("control:edit", args=["enrollments", e.pk]), e.status == "pending")
                 for e in Enrollment.objects.order_by("-created_at")[:5]]
    if u.has_perm("core.view_serviceinquiry"):
        feed += [("bi-clipboard-check", f"{i.name} asked about {i.service_name}", i.created_at,
                  reverse("control:edit", args=["service-inquiries", i.pk]), i.status == "new")
                 for i in ServiceInquiry.objects.order_by("-created_at")[:5]]
    if u.has_perm("core.view_contactmessage"):
        feed += [("bi-chat-left-text", f"{m.name}: {m}", m.created_at,
                  reverse("control:edit", args=["inquiries", m.pk]), m.status == "new")
                 for m in ContactMessage.objects.order_by("-created_at")[:5]]
    feed.sort(key=lambda x: x[2], reverse=True)

    drafts = []
    if u.has_perm("core.view_blogpost"):
        drafts = list(BlogPost.objects.filter(status="draft").order_by("-updated_at")[:4])

    return page(request, "control/overview.html", {
        "todo": todo, "waiting": waiting, "glance": glance, "quick": quick, "feed": feed[:8],
        "drafts": drafts, "today": today, "maintenance_on": settings.MAINTENANCE_MODE or _site_cfg().maintenance_mode,
        "maintenance_env": settings.MAINTENANCE_MODE,
        "show_analytics": u.has_perm("core.view_pageview"),
    }, title="Dashboard")


def _site_cfg():
    from core.settings_models import current
    return current()


@staff_required
def analytics(request):
    require(request.user, "core.view_pageview")
    from core.dashboard import _analytics, _submissions
    today = timezone.localdate()
    a = _analytics(today)
    kpis = [("Page views today", a["today"]), ("Last 7 days", a["week"]), ("Last 30 days", a["month"]),
            ("Visitors (30 days)", a["visitors_month"])]
    return page(request, "control/analytics.html", {"a": a, "s": _submissions(today), "kpis": kpis},
                title="Analytics", crumbs=[("Monitoring", None), ("Analytics", None)])


# --------------------------------------------------------------------------- settings

# --------------------------------------------------------------------------- administrators

def _can_manage_admins(user):
    return user.is_superuser or user.has_perm("auth.change_user")


@staff_required
def admins(request):
    if not (request.user.is_superuser or request.user.has_perm("auth.view_user")):
        raise PermissionDenied
    q = request.GET.get("q", "").strip()
    qs = User.objects.filter(is_staff=True).prefetch_related("groups").order_by("-is_active", "username")
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q))
    from ..models import TwoFactor
    with_2fa = set(TwoFactor.objects.filter(enabled=True).values_list("user_id", flat=True))
    people = [{"u": x, "role": role_of(x), "two_factor": x.pk in with_2fa} for x in qs]
    return page(request, "control/admins.html", {"people": people, "q": q, "can_manage": _can_manage_admins(request.user)},
                title="Administrators", crumbs=[("Administration", None), ("Administrators", None)])


@staff_required
@sensitive_post_parameters("password1", "password2")
def admin_edit(request, pk=None):
    if not _can_manage_admins(request.user):
        raise PermissionDenied
    target = None if pk is None else get_object_or_404(User, pk=pk, is_staff=True)
    if target is not None and target.is_superuser and not request.user.is_superuser:
        raise PermissionDenied
    form = AdministratorForm(request.POST or None, instance=target, creating=target is None,
                             allow_super=request.user.is_superuser)
    if request.method == "POST" and form.is_valid():
        if target is not None and target == request.user and not form.cleaned_data["is_active"]:
            messages.error(request, "You can't deactivate your own account.")
        elif target is not None and target == request.user and target.is_superuser and form.cleaned_data["role"] != "Super Administrator":
            messages.error(request, "You can't remove your own Super Administrator role.")
        else:
            old_role = role_of(target) if target else None
            user = form.save()
            audit.record(request, "create" if target is None else "update", obj=user, module="Administrators",
                         metadata={"role": form.cleaned_data["role"], "previous_role": old_role,
                                   "active": user.is_active})
            if old_role and old_role != form.cleaned_data["role"]:
                audit.record(request, "permissions", obj=user, module="Administrators",
                             message=f"Role changed from {old_role} to {form.cleaned_data['role']}")
            messages.success(request, f"Administrator “{user.get_username()}” saved.")
            return redirect("control:admins")
    title = "New administrator" if target is None else f"Edit {target.get_username()}"
    return page(request, "control/admin_form.html", {"form": form, "target": target,
                                                     "roles": ROLE_DESCRIPTIONS, "pw_form": SetPasswordForm(target) if target else None},
                title=title, crumbs=[("Administrators", reverse("control:admins")), (title, None)])


def _sessions_for(user):
    out = []
    for s in Session.objects.filter(expire_date__gte=timezone.now()).iterator():
        try:
            if str(s.get_decoded().get("_auth_user_id")) == str(user.pk):
                out.append(s)
        except Exception:
            continue
    return out


@staff_required
@require_POST
@sensitive_post_parameters("password1", "password2")
def admin_password(request, pk):
    if not _can_manage_admins(request.user):
        raise PermissionDenied
    target = get_object_or_404(User, pk=pk, is_staff=True)
    if target.is_superuser and not request.user.is_superuser:
        raise PermissionDenied
    form = SetPasswordForm(target, request.POST)
    if form.is_valid():
        target.set_password(form.cleaned_data["password1"])
        target.save()
        if target != request.user:
            for s in _sessions_for(target):
                s.delete()
        audit.record(request, "update", obj=target, module="Administrators", message="Password reset by administrator")
        messages.success(request, f"Password for “{target.get_username()}” changed and their other sessions were signed out.")
    else:
        for errs in form.errors.values():
            for e in errs:
                messages.error(request, e)
    return redirect("control:admin_edit", pk=pk)


@staff_required
@require_POST
def admin_signout(request, pk):
    if not _can_manage_admins(request.user):
        raise PermissionDenied
    target = get_object_or_404(User, pk=pk, is_staff=True)
    if target.is_superuser and not request.user.is_superuser:
        raise PermissionDenied
    n = 0
    for s in _sessions_for(target):
        if s.session_key != request.session.session_key:
            s.delete()
            n += 1
    audit.record(request, "update", obj=target, module="Administrators", message=f"Signed out of {n} session(s)")
    messages.success(request, f"Signed “{target.get_username()}” out of {n} session(s).")
    return redirect("control:admin_edit", pk=pk)


@staff_required
@require_POST
def admin_reset_2fa(request, pk):
    """Super Administrators can switch off two-factor login for someone who lost their phone."""
    from ..models import TwoFactor
    if not request.user.is_superuser:
        raise PermissionDenied
    target = get_object_or_404(User, pk=pk, is_staff=True)
    n, _ = TwoFactor.objects.filter(user=target).delete()
    audit.record(request, "settings", obj=target, module="Administrators", message="Reset two-factor login")
    messages.success(request, f"Two-factor login reset for “{target.get_username()}”. They can set it up again under My profile."
                     if n else "That account doesn't use two-factor login.")
    return redirect("control:admin_edit", pk=pk)


# --------------------------------------------------------------------------- roles

def _perm_matrix():
    rows = []
    for m in REGISTRY.values():
        ct_perms = {p.codename: p for p in Permission.objects.filter(
            content_type__app_label=m.opts.app_label, content_type__model=m.opts.model_name)}
        rows.append({"label": m.label, "group": m.group,
                     "perms": [ct_perms.get(f"{a}_{m.opts.model_name}") for a in ("view", "add", "change", "delete")]})
    extra = [("Activity log", "control", "auditlog"),
             ("Administrators", "auth", "user")]
    for label, app, model in extra:
        ct_perms = {p.codename: p for p in Permission.objects.filter(content_type__app_label=app, content_type__model=model)}
        rows.append({"label": label, "group": "System",
                     "perms": [ct_perms.get(f"{a}_{model}") for a in ("view", "add", "change", "delete")]})
    return rows


@staff_required
def roles(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    groups = list(Group.objects.filter(name__in=ROLES.keys()).prefetch_related("permissions", "user_set"))
    groups.sort(key=lambda g: list(ROLES).index(g.name))
    selected = None
    if request.GET.get("role"):
        selected = next((g for g in groups if str(g.pk) == request.GET["role"]), None)
    selected = selected or (groups[1] if len(groups) > 1 else (groups[0] if groups else None))
    matrix = _perm_matrix()
    if request.method == "POST" and selected is not None:
        if selected.name == "Super Administrator":
            messages.error(request, "Super Administrators always have every permission.")
        else:
            wanted = {int(x) for x in request.POST.getlist("perm") if x.isdigit()}
            managed = {p.pk for row in matrix for p in row["perms"] if p}
            current = set(selected.permissions.values_list("pk", flat=True))
            keep = current - managed
            selected.permissions.set(keep | (wanted & managed))
            added, removed = (wanted & managed) - current, (current & managed) - wanted
            audit.record(request, "permissions", obj=selected, module="Roles & permissions",
                         metadata={"added": sorted(Permission.objects.filter(pk__in=added).values_list("codename", flat=True)),
                                   "removed": sorted(Permission.objects.filter(pk__in=removed).values_list("codename", flat=True))})
            messages.success(request, f"Permissions for {selected.name} saved.")
            return redirect(f"{reverse('control:roles')}?role={selected.pk}")
    have = set(selected.permissions.values_list("pk", flat=True)) if selected else set()
    for row in matrix:
        row["cells"] = [{"perm": p, "on": bool(p and p.pk in have)} for p in row["perms"]]
    return page(request, "control/roles.html", {
        "groups": groups, "selected": selected, "matrix": matrix,
        "selected_desc": ROLE_DESCRIPTIONS.get(selected.name, "") if selected else "",
        "locked": selected is not None and selected.name == "Super Administrator",
    }, title="Roles & permissions", crumbs=[("Administration", None), ("Roles & permissions", None)])


# --------------------------------------------------------------------------- audit log

@staff_required
def audit_log(request):
    require(request.user, "control.view_auditlog")
    qs = AuditLog.objects.select_related("user")
    if not (request.user.is_superuser or request.user.has_perm("control.view_all_audit")):
        qs = qs.exclude(module="Administrators").exclude(action__in=["login", "logout", "login_failed", "permissions"])
    f = {k: request.GET.get(k, "").strip() for k in ("q", "action", "module", "user", "result")}
    if f["q"]:
        qs = qs.filter(Q(object_repr__icontains=f["q"]) | Q(message__icontains=f["q"]) | Q(username__icontains=f["q"]))
    if f["action"]:
        qs = qs.filter(action=f["action"])
    if f["module"]:
        qs = qs.filter(module=f["module"])
    if f["user"]:
        qs = qs.filter(username=f["user"])
    if f["result"] in ("ok", "failed"):
        qs = qs.filter(success=f["result"] == "ok")
    pg = Paginator(qs, 50).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return page(request, "control/audit.html", {
        "page_obj": pg, "f": f, "actions": AuditLog.ACTIONS, "querystring": params.urlencode(),
        "modules": AuditLog.objects.order_by().values_list("module", flat=True).distinct(),
        "users": AuditLog.objects.order_by().exclude(username="").values_list("username", flat=True).distinct(),
    }, title="Activity log", crumbs=[("Administration", None), ("Activity log", None)])


# --------------------------------------------------------------------------- search

@staff_required
def search(request):
    q = request.GET.get("q", "").strip()
    results = []
    if len(q) >= 2:
        for m in REGISTRY.values():
            if not m.can(request.user, "view") or not m.search_fields:
                continue
            cond = Q()
            for f in m.search_fields:
                cond |= Q(**{f"{f}__icontains": q})
            hits = list(m.get_queryset().filter(cond)[:6])
            if hits:
                results.append({"m": m, "hits": [{"title": m.title(o), "subtitle": m.subtitle(o),
                                                  "url": m.url("edit", o.pk)} for o in hits],
                                "more": reverse("control:list", args=[m.key]) + f"?q={q}"})
    return page(request, "control/search.html", {"q": q, "results": results}, title="Search",
                crumbs=[("Search", None)])


# --------------------------------------------------------------------------- media library

@staff_required
def media_library(request):
    from core.cms_models import MediaAsset
    from .. import media_library as lib
    require(request.user, "core.view_mediaasset")
    files = lib.all_files()
    used = lib.usage_map(request.user)
    assets = {a.file.name: a for a in MediaAsset.objects.all()}
    q = request.GET.get("q", "").strip().lower()
    kind = request.GET.get("kind", "")
    state = request.GET.get("state", "")
    cat = request.GET.get("category", "")
    items = []
    for name, f in files.items():
        a = assets.get(name)
        f = dict(f, asset=a, used=used.get(name, []), url=settings.MEDIA_URL + name,
                 title=(a.title if a else "") or name.rsplit("/", 1)[-1], folder=name.rsplit("/", 1)[0] if "/" in name else "")
        if q and q not in name.lower() and q not in f["title"].lower() and not (a and q in a.alt_text.lower()):
            continue
        if kind and f["kind"] != kind:
            continue
        if state == "used" and not f["used"] or state == "unused" and f["used"]:
            continue
        if cat and (not a or a.category != cat):
            continue
        items.append(f)
    items.sort(key=lambda x: x["created"], reverse=True)
    pg = Paginator(items, 36).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    total_size = sum(f["size"] for f in files.values())
    return page(request, "control/media.html", {
        "page_obj": pg, "total": len(items), "all_count": len(files), "total_size": total_size,
        "unused": sum(1 for n in files if n not in used), "q": request.GET.get("q", ""), "kind": kind,
        "state": state, "category": cat, "categories": MediaAsset.CATEGORIES, "querystring": params.urlencode(),
        "can_add": request.user.has_perm("core.add_mediaasset"),
        "can_change": request.user.has_perm("core.change_mediaasset"),
        "can_delete": request.user.has_perm("core.delete_mediaasset"),
    }, title="Media library", crumbs=[("Media", None), ("Media library", None)])


@staff_required
@require_POST
def media_upload(request):
    from .. import media_library as lib
    require(request.user, "core.add_mediaasset")
    files = request.FILES.getlist("files")[:10]
    ok, errors = 0, []
    for f in files:
        try:
            asset = lib.save_upload(f, request.user, category=request.POST.get("category", "general"))
            audit.record(request, "create", obj=asset, module="Media library", message=f"Uploaded {asset.file.name}")
            ok += 1
        except ValueError as exc:
            errors.append(f"{f.name}: {exc}")
    if ok:
        messages.success(request, f"Uploaded {ok} file{'s' if ok != 1 else ''}.")
    for e in errors:
        messages.error(request, e)
    if not files:
        messages.warning(request, "Choose at least one image to upload.")
    return redirect("control:media")


@staff_required
@require_POST
def media_update(request, pk):
    from core.cms_models import MediaAsset
    require(request.user, "core.change_mediaasset")
    a = get_object_or_404(MediaAsset, pk=pk)
    a.title = request.POST.get("title", a.title)[:150]
    a.alt_text = request.POST.get("alt_text", a.alt_text)[:200]
    if request.POST.get("category") in dict(MediaAsset.CATEGORIES):
        a.category = request.POST["category"]
    a.save(update_fields=["title", "alt_text", "category"])
    audit.record(request, "update", obj=a, module="Media library")
    messages.success(request, "File details saved.")
    return redirect(request.POST.get("back") if str(request.POST.get("back", "")).startswith("/admin/") else "control:media")


@staff_required
@require_POST
def media_delete(request):
    from .. import media_library as lib
    require(request.user, "core.delete_mediaasset")
    name = request.POST.get("name", "")
    used = lib.usage_map(request.user).get(name)
    if used:
        messages.error(request, f"“{name}” is used by {len(used)} item(s) on the website, so it can't be deleted. "
                                "Replace it there first.")
        return redirect("control:media")
    try:
        lib.delete_file(name)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("control:media")
    audit.record(request, "delete", module="Media library", message=f"Deleted file {name}")
    messages.success(request, "File deleted.")
    return redirect("control:media")
