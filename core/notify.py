"""Email for the Xenex team and for visitors.

Mail goes out only once an email provider is configured with environment variables
(EMAIL_HOST, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD). Messages are sent from
DEFAULT_FROM_EMAIL (hello@xenexenterprise.pk by default):

* alert()  tells the team about a new submission. Its Reply-To is the visitor, so a
  team member can answer the visitor just by pressing Reply.
* notify_visitor()  sends the visitor a confirmation. Its Reply-To is CONTACT_EMAIL,
  so the visitor's reply lands in the company inbox.

Failures never break a form: they are recorded in the activity log and shown in the
dashboard's notification center.
"""
import logging

from django.conf import settings
from django.core.mail import EmailMessage

log = logging.getLogger(__name__)

SIGNATURE = ("\n\n--\nXenex Enterprise\nYour Vision, Our Technology\n"
             "https://www.xenexenterprise.pk")


def enabled():
    return bool(getattr(settings, "EMAIL_HOST", "") and getattr(settings, "ALERT_EMAILS", []))


def _contact():
    return getattr(settings, "CONTACT_EMAIL", "") or settings.DEFAULT_FROM_EMAIL


def _send(subject, body, to, reply_to=None):
    msg = EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, to,
                       reply_to=[r for r in (reply_to or []) if r])
    msg.send()


def _log_failure(subject, exc):
    log.warning("Email failed", exc_info=True)
    try:
        from control.models import AuditLog
        AuditLog.objects.create(action="email", module="Email", success=False,
                                message=f"Could not send “{subject}”: {exc.__class__.__name__}"[:500])
    except Exception:
        pass


def alert(request, subject, lines, link_path="", reply_to=None):
    """Email the team. reply_to: the visitor's address, so Reply answers them directly."""
    if not enabled():
        return False
    body = "\n".join(lines)
    if link_path and request is not None:
        body += f"\n\nOpen in the dashboard: {request.scheme}://{request.get_host()}{link_path}"
    if reply_to:
        body += "\n\nReply to this email to answer them directly."
    subject = f"[Xenex] {subject}"
    try:
        _send(subject, body, settings.ALERT_EMAILS, [reply_to] if reply_to else None)
        return True
    except Exception as exc:  # never break the visitor's form submission
        _log_failure(subject, exc)
        return False


def notify_visitor(to, subject, body):
    """Email a visitor or student. Their reply goes to the company inbox."""
    if not getattr(settings, "EMAIL_HOST", "") or not to:
        return False
    try:
        _send(subject, body + SIGNATURE, [to], [_contact()])
        return True
    except Exception as exc:
        _log_failure(subject, exc)
        return False
