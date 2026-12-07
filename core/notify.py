"""Email alerts to the Xenex team for new submissions.

Off until an email provider is configured with environment variables
(EMAIL_HOST, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, ALERT_EMAILS). Failures are
recorded in the activity log and shown in the dashboard's notification center.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail

log = logging.getLogger(__name__)


def enabled():
    return bool(getattr(settings, "EMAIL_HOST", "") and getattr(settings, "ALERT_EMAILS", []))


def alert(request, subject, lines, link_path=""):
    if not enabled():
        return False
    body = "\n".join(lines)
    if link_path and request is not None:
        body += f"\n\nOpen in the dashboard: {request.scheme}://{request.get_host()}{link_path}"
    try:
        send_mail(f"[Xenex] {subject}", body, settings.DEFAULT_FROM_EMAIL, settings.ALERT_EMAILS)
        return True
    except Exception as exc:  # never break the visitor's form submission
        log.warning("Alert email failed", exc_info=True)
        try:
            from control.models import AuditLog
            AuditLog.objects.create(action="email", module="Email", success=False,
                                    message=f"Could not send “{subject}”: {exc.__class__.__name__}"[:500])
        except Exception:
            pass
        return False
