"""Security helpers: response headers, public-form rate limiting and a spam honeypot."""
import hashlib
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

# Everything the site uses is served from its own domain (fonts, icons, scripts).
# Inline scripts/styles are still used by the templates, hence 'unsafe-inline'.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: https:",
    "font-src 'self' data:",
    "connect-src 'self'",
    # Academy lesson videos (YouTube, Vimeo, Google Drive)
    "frame-src https://www.google.com https://www.youtube-nocookie.com "
    "https://player.vimeo.com https://drive.google.com",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "object-src 'none'",
])


class SecurityHeadersMiddleware:
    """Adds Content-Security-Policy and Permissions-Policy to every response."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", CSP)
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        if request.path.startswith(("/admin", "/academy")):
            response.setdefault("Cache-Control", "no-store, private")
        return response


# --------------------------------------------------------------------------- rate limiting

def _client_ip(request):
    return (request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
            or request.META.get("REMOTE_ADDR", "") or "unknown")


def _key(scope, request):
    raw = f"{settings.SECRET_KEY}|form|{scope}|{_client_ip(request)}"
    return hashlib.sha256(raw.encode()).hexdigest()


def rate_limited(request, scope, limit=5, minutes=10):
    """True if this visitor already sent `limit` submissions of this form in the last `minutes`.

    Stored in the database so it works across serverless instances. Only a salted
    hash of the IP address is kept, never the address itself.
    """
    from control.models import LoginAttempt  # reuses the hashed-key table used for login throttling

    since = timezone.now() - timedelta(minutes=minutes)
    return LoginAttempt.objects.filter(key=_key(scope, request), created_at__gte=since).count() >= limit


def note_submission(request, scope):
    from control.models import LoginAttempt

    LoginAttempt.objects.create(key=_key(scope, request))


HONEYPOT = "company_website"


def is_spam(request):
    """Bots fill in every field, including the hidden honeypot one people never see."""
    return bool(request.POST.get(HONEYPOT, "").strip())
