"""Numbers for the dashboard's Analytics page (page views and form submissions over time)."""
from datetime import timedelta

from django.db.models import Count
from django.db.models.functions import TruncDate

from .models import ContactMessage, Enrollment, ServiceInquiry, Subscriber
from .site_models import PageView

TREND_DAYS = 30


def _daily(qs, field, start, days):
    """Counts per day for the last `days` days (oldest first)."""
    rows = (qs.filter(**{f"{field}__date__gte": start})
            .annotate(day=TruncDate(field)).values("day").annotate(n=Count("id")))
    by_day = {r["day"]: r["n"] for r in rows}
    return [by_day.get(start + timedelta(days=i), 0) for i in range(days)]


def _analytics(today):
    start = today - timedelta(days=TREND_DAYS - 1)
    month = PageView.objects.filter(created_at__date__gte=start)
    week = PageView.objects.filter(created_at__date__gte=today - timedelta(days=6))
    prev_week = PageView.objects.filter(created_at__date__gte=today - timedelta(days=13),
                                        created_at__date__lt=today - timedelta(days=6))
    views_day = _daily(PageView.objects.all(), "created_at", start, TREND_DAYS)
    uniq_rows = (month.annotate(day=TruncDate("created_at")).values("day")
                 .annotate(n=Count("visitor", distinct=True)))
    uniq_by_day = {r["day"]: r["n"] for r in uniq_rows}
    devices = {r["device"]: r["n"] for r in month.values("device").annotate(n=Count("id"))}
    total_dev = sum(devices.values()) or 1
    week_n, prev_n = week.count(), prev_week.count()
    return {
        "today": PageView.objects.filter(created_at__date=today).count(),
        "week": week_n,
        "week_change": (round((week_n - prev_n) * 100 / prev_n) if prev_n else None),
        "month": sum(views_day),
        "visitors_month": month.values("visitor").distinct().count(),
        "top_pages": list(month.values("path").annotate(n=Count("id"), u=Count("visitor", distinct=True))
                          .order_by("-n")[:8]),
        "top_referrers": list(month.exclude(referrer="").values("referrer").annotate(n=Count("id"))
                              .order_by("-n")[:6]),
        "devices": [{"name": label, "n": devices.get(key, 0), "pct": round(devices.get(key, 0) * 100 / total_dev)}
                    for key, label in PageView.DEVICES],
        "chart": {
            "labels": [(start + timedelta(days=i)).strftime("%d %b") for i in range(TREND_DAYS)],
            "views": views_day,
            "visitors": [uniq_by_day.get(start + timedelta(days=i), 0) for i in range(TREND_DAYS)],
        },
    }


def _submissions(today):
    start = today - timedelta(days=TREND_DAYS - 1)
    return {
        "labels": [(start + timedelta(days=i)).strftime("%d %b") for i in range(TREND_DAYS)],
        "series": [
            {"name": "Course enrollments", "data": _daily(Enrollment.objects.all(), "created_at", start, TREND_DAYS)},
            {"name": "Service inquiries", "data": _daily(ServiceInquiry.objects.all(), "created_at", start, TREND_DAYS)},
            {"name": "Contact messages", "data": _daily(ContactMessage.objects.all(), "created_at", start, TREND_DAYS)},
            {"name": "New subscribers", "data": _daily(Subscriber.objects.all(), "created_at", start, TREND_DAYS)},
        ],
    }
