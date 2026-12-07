"""Notification center: things that need an administrator's attention.

Built live from the database on each page load (no separate table to keep in
sync), and filtered by the user's permissions so nobody sees counts for
sections they can't open.
"""
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone


def _list(key, query=""):
    return reverse("control:list", args=[key]) + (f"?{query}" if query else "")


def collect(user):
    from core.models import BlogPost, ContactMessage, Enrollment, ServiceInquiry

    from .models import AuditLog

    now = timezone.now()
    items, counts = [], {}

    if user.has_perm("academy.view_order"):
        from academy.models import Order
        n = Order.objects.filter(status="pending").count()
        counts["orders"] = n
        if n:
            items.append({"icon": "bi-receipt", "title": f"{n} payment{'s' if n != 1 else ''} to confirm",
                          "text": "Academy course orders", "url": _list("orders", "status=pending"), "warn": True})

    if user.has_perm("core.view_enrollment"):
        n = Enrollment.objects.filter(status="pending").count()
        counts["enrollments"] = n
        if n:
            items.append({"icon": "bi-person-check", "title": f"{n} course application{'s' if n != 1 else ''}",
                          "text": "Waiting for review", "url": _list("enrollments", "status=pending"), "warn": True})

    if user.has_perm("core.view_serviceinquiry"):
        n = ServiceInquiry.objects.filter(status="new").count()
        counts["service-inquiries"] = n
        if n:
            items.append({"icon": "bi-clipboard-check", "title": f"{n} new service request{'s' if n != 1 else ''}",
                          "text": "Waiting to be read", "url": _list("service-inquiries", "status=new"), "warn": True})

    if user.has_perm("core.view_contactmessage"):
        n = ContactMessage.objects.filter(status="new").count()
        counts["inquiries"] = n
        if n:
            items.append({"icon": "bi-chat-left-text", "title": f"{n} new message{'s' if n != 1 else ''}",
                          "text": "Waiting to be read", "url": _list("inquiries", "status=new"), "warn": True})

    if user.has_perm("core.view_blogpost"):
        n = BlogPost.objects.filter(status="draft").count()
        if n:
            items.append({"icon": "bi-journal-richtext", "title": f"{n} blog post{'s' if n != 1 else ''} in draft",
                          "text": "Not yet published", "url": _list("blog", "status=draft"), "warn": False})

    if user.is_superuser:
        n = AuditLog.objects.filter(action="login_failed", created_at__gte=now - timedelta(hours=24)).count()
        if n >= 5:
            items.append({"icon": "bi-shield-exclamation", "title": f"{n} failed logins in 24 hours",
                          "text": "Review the activity log", "url": reverse("control:audit") + "?action=login_failed",
                          "warn": True})

    if user.is_superuser:
        n = AuditLog.objects.filter(action="email", success=False, created_at__gte=now - timedelta(days=1)).count()
        if n:
            items.append({"icon": "bi-envelope-exclamation", "title": f"{n} alert email{'s' if n != 1 else ''} failed",
                          "text": "Check the email settings in Vercel", "url": reverse("control:audit") + "?action=email",
                          "warn": True})

    return {"items": items, "count": sum(1 for i in items if i["warn"]), "counts": counts}
