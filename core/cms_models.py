"""Site-wide extras managed from the dashboard: announcement banners and the media library.

Imported at the bottom of core/models.py so Django picks the models up.
"""
from django.db import models
from django.utils import timezone

PUBLISH = [("published", "Published"), ("draft", "Draft"), ("archived", "Archived")]


class Announcement(models.Model):
    """A banner shown at the bottom of every public page while active."""
    STYLES = [("info", "Purple"), ("success", "Green"), ("warning", "Orange")]
    message = models.CharField(max_length=220)
    link_text = models.CharField(max_length=60, blank=True)
    link_url = models.CharField(max_length=255, blank=True, help_text="Full URL or a site path like /courses/")
    style = models.CharField(max_length=10, choices=STYLES, default="info")
    starts_at = models.DateTimeField(null=True, blank=True, help_text="Leave empty to show immediately")
    ends_at = models.DateTimeField(null=True, blank=True, help_text="Leave empty to show until switched off")
    sort_order = models.IntegerField(default=0)
    status = models.CharField(max_length=10, choices=PUBLISH, default="draft")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "-id"]
        verbose_name = "announcement banner"

    def __str__(self):
        return self.message[:60]

    @classmethod
    def current(cls):
        now = timezone.now()
        return (cls.objects.filter(status="published")
                .filter(models.Q(starts_at__isnull=True) | models.Q(starts_at__lte=now))
                .filter(models.Q(ends_at__isnull=True) | models.Q(ends_at__gt=now))
                .first())

    @property
    def safe_link(self):
        """Only allow http(s) links and site paths (no javascript: or protocol-relative URLs)."""
        url = (self.link_url or "").strip()
        if url.startswith(("https://", "http://")) or (url.startswith("/") and not url.startswith("//")):
            return url
        return ""


class MediaAsset(models.Model):
    """A file uploaded through the media library, with its description and size details."""
    CATEGORIES = [("general", "General"), ("blog", "Blog images"), ("services", "Services"),
                  ("courses", "Courses"), ("documents", "Documents")]
    file = models.FileField(upload_to="library/")
    title = models.CharField(max_length=150, blank=True)
    alt_text = models.CharField(max_length=200, blank=True, help_text="Describe the image for screen readers")
    category = models.CharField(max_length=20, choices=CATEGORIES, default="general", db_index=True)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    size = models.PositiveIntegerField(default=0)
    uploaded_by = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "media file"

    def __str__(self):
        return self.title or self.file.name.rsplit("/", 1)[-1]
