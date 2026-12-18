"""Site-wide request handling: maintenance mode and privacy-friendly visitor analytics."""
import hashlib
import logging
import random
from datetime import timedelta
from urllib.parse import urlparse

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils import timezone

log = logging.getLogger(__name__)

SKIP_PREFIXES = ("/admin", "/dashboard", "/static", "/media", "/favicon", "/robots.txt", "/sitemap", "/llms.txt", "/.well-known")
BOT_WORDS = ("bot", "crawl", "spider", "slurp", "facebookexternalhit", "preview", "monitor", "curl", "wget",
             "python-requests", "headless", "lighthouse", "vercel")
ANALYTICS_KEEP_DAYS = 365


def _is_on(value):
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _is_staff(request):
    user = getattr(request, "user", None)
    return bool(user and user.is_authenticated and user.is_staff)


class MaintenanceModeMiddleware:
    """When maintenance mode is on (dashboard setting or MAINTENANCE_MODE variable), visitors see a maintenance page.

    Logged-in admins still see the normal site, and /admin/ always works.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith(SKIP_PREFIXES) or _is_staff(request):
            return self.get_response(request)
        from .settings_models import current
        cfg = current()
        if getattr(settings, "MAINTENANCE_MODE", False) or cfg.maintenance_mode:
            html = render_to_string("maintenance.html", {
                "message": cfg.maintenance_message, "site_name": cfg.site_name})
            response = HttpResponse(html, status=503)
            response["Retry-After"] = "3600"
            return response
        return self.get_response(request)


def _device(ua):
    ua = ua.lower()
    if "ipad" in ua or "tablet" in ua or ("android" in ua and "mobile" not in ua):
        return "tablet"
    if "mobi" in ua or "iphone" in ua or "android" in ua:
        return "mobile"
    return "desktop"


class PageViewMiddleware:
    """Counts visits to public pages for the dashboard.

    Stores only the page, the referring website, the device type and an
    anonymous visitor ID that changes every day (no cookies, no IP addresses).
    Admins' own visits and bots are not counted.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            self._record(request, response)
        except Exception:
            log.warning("Page view not recorded", exc_info=True)
        return response

    def _record(self, request, response):
        if request.method != "GET" or response.status_code != 200:
            return
        if not response.get("Content-Type", "").startswith("text/html"):
            return
        if request.path.startswith(SKIP_PREFIXES) or _is_staff(request):
            return
        ua = request.META.get("HTTP_USER_AGENT", "")
        if not ua or any(w in ua.lower() for w in BOT_WORDS):
            return
        if request.headers.get("Purpose") == "prefetch" or request.headers.get("Sec-Purpose", "").startswith("prefetch"):
            return

        from .site_models import PageView

        ip = (request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
              or request.META.get("REMOTE_ADDR", ""))
        day = timezone.localdate().isoformat()
        visitor = hashlib.sha256(f"{settings.SECRET_KEY}|{day}|{ip}|{ua}".encode()).hexdigest()[:32]

        referrer = ""
        ref = request.META.get("HTTP_REFERER", "")
        if ref:
            host = (urlparse(ref).hostname or "").lower()
            if host.startswith("www."):
                host = host[4:]
            own = request.get_host().split(":")[0].lower()
            if own.startswith("www."):
                own = own[4:]
            if host and host != own:
                referrer = host[:190]

        PageView.objects.create(path=request.path[:255], referrer=referrer, device=_device(ua), visitor=visitor)

        # Occasionally prune old rows so the table stays small.
        if random.random() < 0.002:
            PageView.objects.filter(created_at__lt=timezone.now() - timedelta(days=ANALYTICS_KEEP_DAYS)).delete()
