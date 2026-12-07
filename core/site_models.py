"""Visitor analytics. Imported at the bottom of core/models.py so Django picks it up."""
from django.db import models


class PageView(models.Model):
    """One visit to a public page. No cookies, no raw IP addresses stored."""
    DEVICES = [("desktop", "Desktop"), ("mobile", "Mobile"), ("tablet", "Tablet")]
    path = models.CharField(max_length=255, db_index=True)
    referrer = models.CharField(max_length=190, blank=True, db_index=True, help_text="Referring website")
    device = models.CharField(max_length=10, choices=DEVICES, default="desktop")
    visitor = models.CharField(max_length=32, db_index=True, help_text="Anonymous daily visitor ID")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-id"]
        verbose_name = "page view"

    def __str__(self):
        return self.path
