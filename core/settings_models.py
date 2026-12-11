"""Website settings edited in the dashboard (Settings -> Website settings).

There is only ever one row. Its defaults are the texts the site shipped with
(core/content.py), so a new database shows exactly the same website until
someone changes a setting.
"""
import os
import re

from django.db import models

from . import content

_S = content.SITE


def _env(name):
    return os.environ.get(name, "").strip()


class SiteSettings(models.Model):
    # --- Company
    site_name = models.CharField("short name", max_length=60, default=_S["site_name"],
                                 help_text="Used in page titles, e.g. “Xenex”.")
    company_name = models.CharField(max_length=120, default=_S["company_name"])
    tagline = models.CharField(max_length=160, default=_S["tagline"])
    footer_text = models.CharField("footer text", max_length=255, default=_S["footer_text"],
                                   help_text="Short line under the logo in the footer.")

    # --- Contact
    phone = models.CharField(max_length=40, default=_S["phone"], help_text="Shown as written, e.g. +92 335 6863761.")
    email = models.EmailField(default=_S["email"])
    location = models.CharField(max_length=160, default=_S["location"])
    working_hours = models.TextField(default=f"Monday - Friday: {_S['hours_weekdays']}\nSaturday - Sunday: Closed",
                                     help_text="One line per row, shown on the Contact page.")
    whatsapp = models.CharField("WhatsApp number", max_length=40, blank=True,
                                help_text="Optional. Adds a WhatsApp button to the Contact page and footer.")

    # --- Social media (empty = hidden)
    facebook_url = models.URLField("Facebook", blank=True)
    instagram_url = models.URLField("Instagram", blank=True)
    linkedin_url = models.URLField("LinkedIn", blank=True)
    youtube_url = models.URLField("YouTube", blank=True)
    x_url = models.URLField("X (Twitter)", blank=True)
    tiktok_url = models.URLField("TikTok", blank=True)

    # --- Search engines
    seo_title = models.CharField("homepage title", max_length=120, default=_S["seo_title"],
                                 help_text="Title Google shows for the homepage (about 60 characters).")
    seo_description = models.TextField("homepage description", max_length=320, default=_S["seo_description"],
                                       help_text="Summary Google shows under the title (about 155 characters).")
    seo_keywords = models.CharField("keywords", max_length=255, default=_S["seo_keywords"], blank=True)

    # --- Homepage & About page
    mission_title = models.CharField(max_length=160, default=content.MISSION_TITLE)
    mission = models.TextField("mission text", default=content.MISSION)
    vision_title = models.CharField(max_length=160, default=content.VISION_TITLE)
    vision = models.TextField("vision text", default=content.VISION)

    # --- Legal pages
    privacy_policy = models.TextField(default=content.PAGES["privacy-policy"]["body"].strip(),
                                      help_text="Page text. Use <h2> for headings and <p> for paragraphs.")
    terms = models.TextField("terms of use", default=content.PAGES["terms"]["body"].strip(),
                             help_text="Page text. Use <h2> for headings and <p> for paragraphs.")
    legal_updated = models.DateField("legal pages last updated", null=True, blank=True,
                                     help_text="Shown at the bottom of both pages. Set automatically when you change them.")

    # --- Academy payment details (shown on the checkout page; empty methods are hidden)
    bank_name = models.CharField("bank", max_length=80, blank=True)
    bank_title = models.CharField("bank account title", max_length=120, blank=True)
    bank_account = models.CharField("bank account number", max_length=60, blank=True)
    bank_iban = models.CharField("IBAN", max_length=60, blank=True)
    jazzcash_title = models.CharField("JazzCash account title", max_length=120, blank=True)
    jazzcash_number = models.CharField("JazzCash number", max_length=40, blank=True)
    easypaisa_title = models.CharField("Easypaisa account title", max_length=120, blank=True)
    easypaisa_number = models.CharField("Easypaisa number", max_length=40, blank=True)

    # --- Maintenance
    maintenance_mode = models.BooleanField("show the maintenance page to visitors", default=False,
                                           help_text="Logged-in administrators still see the normal website.")
    maintenance_message = models.CharField(max_length=255, default=_S["maintenance_message"])

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "website settings"
        verbose_name_plural = "website settings"

    def __str__(self):
        return "Website settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        try:
            old = SiteSettings.objects.filter(pk=1).values("privacy_policy", "terms").first()
        except Exception:
            old = None
        if old and (old["privacy_policy"] != self.privacy_policy or old["terms"] != self.terms):
            from django.utils import timezone
            self.legal_updated = timezone.localdate()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        return None  # the settings row is never deleted

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    # ---------------------------------------------------------------- values for templates
    def as_site(self):
        """The dict templates read as {{ site.* }} (same keys as content.SITE)."""
        digits = re.sub(r"[^\d+]", "", self.phone)
        hours = [h.strip() for h in self.working_hours.splitlines() if h.strip()]
        wa = re.sub(r"\D", "", self.whatsapp)
        return dict(content.SITE, site_name=self.site_name, company_name=self.company_name, tagline=self.tagline,
                    footer_text=self.footer_text, seo_title=self.seo_title, seo_description=self.seo_description,
                    seo_keywords=self.seo_keywords, phone=self.phone, phone_link=digits, email=self.email,
                    location=self.location, working_hours=hours, whatsapp=self.whatsapp,
                    whatsapp_link=f"https://wa.me/{wa}" if wa else "",
                    maintenance_message=self.maintenance_message)

    def social_links(self):
        links = [("Facebook", "fab fa-facebook-f", self.facebook_url),
                 ("Instagram", "fab fa-instagram", self.instagram_url),
                 ("LinkedIn", "fab fa-linkedin-in", self.linkedin_url),
                 ("YouTube", "fab fa-youtube", self.youtube_url),
                 ("X", "fab fa-x-twitter", self.x_url),
                 ("TikTok", "fab fa-tiktok", self.tiktok_url)]
        return [link for link in links if link[2]]

    def payment_methods(self):
        """Checkout payment options. A dashboard value wins; the old environment variables still work."""
        def v(field, env):
            return getattr(self, field) or _env(env)
        methods = [
            {"key": "bank", "label": "Bank transfer", "icon": "fa-building-columns",
             "rows": [("Bank", v("bank_name", "PAY_BANK_NAME")), ("Account title", v("bank_title", "PAY_BANK_TITLE")),
                      ("Account number", v("bank_account", "PAY_BANK_ACCOUNT")), ("IBAN", v("bank_iban", "PAY_BANK_IBAN"))]},
            {"key": "jazzcash", "label": "JazzCash", "icon": "fa-mobile-screen-button",
             "rows": [("Account title", v("jazzcash_title", "PAY_JAZZCASH_TITLE")),
                      ("Mobile number", v("jazzcash_number", "PAY_JAZZCASH_NUMBER"))]},
            {"key": "easypaisa", "label": "Easypaisa", "icon": "fa-wallet",
             "rows": [("Account title", v("easypaisa_title", "PAY_EASYPAISA_TITLE")),
                      ("Mobile number", v("easypaisa_number", "PAY_EASYPAISA_NUMBER"))]},
        ]
        out = []
        for m in methods:
            if any(val for k, val in m["rows"] if k != "Account title"):
                m["rows"] = [(k, val) for k, val in m["rows"] if val]
                out.append(m)
        return out


def current():
    """The settings row, or an unsaved default copy if the database isn't ready yet."""
    try:
        return SiteSettings.load()
    except Exception:
        return SiteSettings(pk=1)
