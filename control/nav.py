"""Sidebar navigation, built per user so people only see sections they can open."""
from django.urls import reverse

from .modules import REGISTRY

GROUP_ORDER = ["Overview", "Inbox", "Website", "Academy", "Reports", "Settings"]


def build_nav(request, counts=None):
    user = request.user
    path = request.path
    groups = {name: [] for name in GROUP_ORDER}

    counts = counts or {}

    def add(group, label, url, icon, active=None, count=0):
        groups[group].append({"label": label, "url": url, "icon": icon, "count": count,
                              "active": active if active is not None else path.startswith(url)})

    home = reverse("control:overview")
    add("Overview", "Dashboard", home, "bi-grid-1x2", path == home)
    for m in REGISTRY.values():
        if m.can(user, "view") and not m.nav_hidden:
            add(m.group, m.label, reverse("control:list", args=[m.key]), m.icon, count=counts.get(m.key, 0))
    if user.has_perm("core.view_mediaasset"):
        add("Website", "Images & files", reverse("control:media"), "bi-images")
    if user.has_perm("core.view_pageview"):
        add("Reports", "Visitors & trends", reverse("control:analytics"), "bi-bar-chart-line")
    if user.is_superuser or user.has_perm("auth.view_user"):
        add("Settings", "Team members", reverse("control:admins"), "bi-person-gear")
    if user.is_superuser:
        add("Settings", "Roles & permissions", reverse("control:roles"), "bi-shield-lock")
    if user.has_perm("control.view_auditlog"):
        add("Settings", "Activity log", reverse("control:audit"), "bi-clock-history")
    out = []
    for g, items in groups.items():
        if not items:
            continue
        count = sum(i["count"] for i in items)
        # Inbox and Website stay open; other groups open when you're inside them (the menu remembers your choice).
        is_open = g in ("Inbox", "Website") or any(i["active"] for i in items)
        out.append({"name": g, "items": items, "count": count, "open": is_open})
    return out
