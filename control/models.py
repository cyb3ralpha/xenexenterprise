"""Dashboard-owned data: the audit trail and login attempt tracking."""
from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """One administrative action. Read-only in the dashboard; never stores passwords or secrets."""
    ACTIONS = [
        ("create", "Created"), ("update", "Updated"), ("delete", "Deleted"), ("publish", "Published"),
        ("unpublish", "Unpublished"), ("archive", "Archived"), ("restore", "Restored"), ("approve", "Approved"), ("reject", "Rejected"), ("export", "Exported"),
        ("login", "Logged in"), ("logout", "Logged out"), ("login_failed", "Failed login"),
        ("settings", "Changed settings"), ("download", "Downloaded"), ("email", "Email"), ("permissions", "Changed permissions"), ("bulk", "Bulk action"),
        ("other", "Other"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="audit_entries")
    username = models.CharField(max_length=150, blank=True, help_text="Kept even if the account is deleted")
    action = models.CharField(max_length=20, choices=ACTIONS, db_index=True)
    module = models.CharField(max_length=60, blank=True, db_index=True)
    object_id = models.CharField(max_length=64, blank=True)
    object_repr = models.CharField(max_length=200, blank=True)
    message = models.CharField(max_length=500, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    success = models.BooleanField(default=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "audit log entry"
        verbose_name_plural = "audit log"
        permissions = [("view_all_audit", "Can view the full audit log")]

    def __str__(self):
        return f"{self.username or 'system'} {self.get_action_display()} {self.object_repr}".strip()

    @property
    def details(self):
        """Readable one-line summary of the metadata."""
        parts = []
        for k, v in (self.metadata or {}).items():
            if isinstance(v, (list, tuple)):
                v = ", ".join(str(x) for x in v) or "none"
            parts.append(f"{k.replace('_', ' ').capitalize()}: {v}")
        return "; ".join(parts)


class LoginAttempt(models.Model):
    """Failed dashboard logins, used for brute-force protection (works across serverless instances)."""
    key = models.CharField(max_length=64, db_index=True, help_text="Hash of username + IP")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.key


class TwoFactor(models.Model):
    """Authenticator-app (TOTP) two-factor login for one administrator."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="two_factor")
    secret = models.CharField(max_length=64, help_text="Base32 TOTP secret")
    enabled = models.BooleanField(default=False)
    recovery_codes = models.TextField(blank=True, help_text="SHA-256 hashes of unused recovery codes, one per line")
    last_used_step = models.BigIntegerField(default=0, help_text="Stops a code from being used twice")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "two-factor login"

    def __str__(self):
        return f"2FA for {self.user}"


class ContentRevision(models.Model):
    """A saved copy of a record, taken each time it is created or edited in the dashboard."""
    content_type = models.ForeignKey("contenttypes.ContentType", on_delete=models.CASCADE)
    object_id = models.CharField(max_length=64, db_index=True)
    data = models.JSONField(help_text="Serialized copy of the record")
    summary = models.CharField(max_length=300, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    username = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["content_type", "object_id", "-created_at"])]

    def __str__(self):
        return f"{self.content_type} #{self.object_id} @ {self.created_at:%Y-%m-%d %H:%M}"
