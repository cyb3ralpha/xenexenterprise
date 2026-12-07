"""Write entries to the audit log. Call `record(...)` from views after an action succeeds (or fails)."""
import logging

from .models import AuditLog

log = logging.getLogger(__name__)

SENSITIVE = ("password", "secret", "token", "key")


def client_ip(request):
    if request is None:
        return None
    ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR")
    return ip or None


def _clean(meta):
    return {k: ("[hidden]" if any(s in k.lower() for s in SENSITIVE) else v) for k, v in (meta or {}).items()}


def record(request, action, *, obj=None, module="", message="", metadata=None, success=True, user=None,
           username=""):
    try:
        u = user if user is not None else getattr(request, "user", None)
        if u is not None and not getattr(u, "is_authenticated", False):
            u = None
        AuditLog.objects.create(
            user=u, username=(u.get_username() if u else username)[:150], action=action, module=module[:60],
            object_id=str(getattr(obj, "pk", "") or "")[:64], object_repr=(str(obj) if obj is not None else "")[:200],
            message=message[:500], metadata=_clean(metadata), success=success, ip_address=client_ip(request))
    except Exception:  # auditing must never break the action itself
        log.warning("Could not write audit log entry", exc_info=True)
