"""Database models for the Xenex Enterprise website.

Content (services, courses, blog posts, newsletter issues) is managed in the
dashboard at /admin/. Submissions from the public forms (contact messages,
service inquiries, course enrollments, newsletter sign-ups) are stored here too.
"""
import re
import secrets

from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

PUBLISH = [("published", "Published"), ("draft", "Draft"), ("archived", "Archived")]

# Font Awesome icons used when a service has no icon set (same mapping the PHP site used).
SERVICE_ICONS = {
    "artificial intelligence": "fa-brain", "cyber security": "fa-shield-halved", "cybersecurity": "fa-shield-halved",
    "web development": "fa-code", "digital marketing": "fa-bullhorn", "graphic designing": "fa-pen-fancy",
    "branding": "fa-tag", "business consulting": "fa-handshake", "development": "fa-laptop-code",
    "security audit": "fa-magnifying-glass-chart", "soc analysis": "fa-chart-pie", "videography": "fa-video",
    "entrepreneurship": "fa-lightbulb", "app development": "fa-mobile-screen-button", "ui/ux design": "fa-paintbrush",
    "cloud computing": "fa-cloud", "data analytics": "fa-chart-line", "software development": "fa-laptop-code",
}


def lines(text):
    return [ln.strip() for ln in (text or "").splitlines() if ln.strip()]


def make_reference(prefix):
    return f"{prefix}-{secrets.token_hex(3).upper()}"


# --------------------------------------------------------------------------- content

class Service(models.Model):
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160, unique=True)
    category = models.CharField(max_length=100, blank=True, help_text="e.g. Technology, Security, Marketing")
    icon = models.CharField(max_length=60, blank=True,
                            help_text="Font Awesome icon name, e.g. fa-code. Leave empty to pick one automatically.")
    description = models.TextField(help_text="Short summary shown on the services cards and at the top of the page")
    details = models.TextField(blank=True, help_text="Longer 'About this service' text. One paragraph per line.")
    features = models.TextField(blank=True, help_text="Key features, one per line")
    technologies = models.TextField(blank=True, help_text="Technologies used, one per line")
    is_featured = models.BooleanField(default=False, verbose_name="featured",
                                      help_text="Featured services appear on the homepage")
    sort_order = models.IntegerField(default=0)
    status = models.CharField(max_length=10, choices=PUBLISH, default="published")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_featured", "sort_order", "name"]

    def __str__(self):
        return self.name

    @classmethod
    def public(cls):
        return cls.objects.filter(status="published")

    @property
    def icon_class(self):
        icon = (self.icon or "").strip() or SERVICE_ICONS.get(self.name.strip().lower(), "fa-gears")
        return icon if icon.startswith("fa-") else f"fa-{icon}"

    def feature_list(self):
        return lines(self.features)

    def technology_list(self):
        return lines(self.technologies)

    def detail_paragraphs(self):
        return lines(self.details) or [self.description]

    def get_url(self):
        return reverse("service_detail", args=[self.slug])


class Course(models.Model):
    STATUS = [("active", "Active (open for enrollment)"), ("closed", "Closed"), ("draft", "Draft")]
    title = models.CharField(max_length=190)
    slug = models.SlugField(max_length=200, unique=True)
    description = models.TextField()
    modules = models.TextField(blank=True, help_text="Course modules, one per line")
    duration = models.CharField(max_length=60, blank=True, help_text="e.g. 6 Weeks")
    target_audience = models.CharField(max_length=150, blank=True, help_text="e.g. FSc Students")
    price_full = models.DecimalField(max_digits=10, decimal_places=0, default=0, verbose_name="full course fee (Rs.)")
    price_per_lesson = models.DecimalField(max_digits=10, decimal_places=0, default=0,
                                           verbose_name="per lesson fee (Rs.)")
    # Xenex Academy (online portal)
    LEVELS = [("beginner", "Beginner"), ("intermediate", "Intermediate"), ("advanced", "Advanced"),
              ("all", "All levels")]
    sell_online = models.BooleanField(default=False, verbose_name="sold in the online Academy",
                                      help_text="Students can buy this course and watch its lessons at /academy/")
    online_price = models.DecimalField(max_digits=10, decimal_places=0, null=True, blank=True,
                                       verbose_name="online price (Rs.)",
                                       help_text="Price in the Academy. Empty = full course fee. 0 = free.")
    access_days = models.PositiveIntegerField(default=0, verbose_name="access period (days)",
                                              help_text="How long students keep access after buying. 0 = lifetime.")
    level = models.CharField(max_length=15, choices=LEVELS, blank=True)
    instructor = models.CharField(max_length=150, blank=True)
    cover_image = models.ImageField(upload_to="courses/", blank=True)
    outcomes = models.TextField(blank=True, verbose_name="what students will learn", help_text="One per line")
    sort_order = models.IntegerField(default=0)
    status = models.CharField(max_length=10, choices=STATUS, default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "-id"]

    def __str__(self):
        return self.title

    @property
    def academy_price(self):
        return self.price_full if self.online_price is None else self.online_price

    @property
    def in_academy(self):
        return self.sell_online and self.status != "draft"

    def outcome_list(self):
        return lines(self.outcomes)

    @classmethod
    def public(cls):
        """Courses visitors can see (closed courses stay visible but can't be enrolled in)."""
        return cls.objects.exclude(status="draft")

    @property
    def is_open(self):
        return self.status == "active"

    @property
    def badge(self):
        return {"active": "Active", "closed": "Closed"}.get(self.status, self.get_status_display())

    def module_list(self):
        return lines(self.modules)

    def get_url(self):
        return reverse("course_detail", args=[self.slug])


class BlogPost(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=210, unique=True)
    excerpt = models.CharField(max_length=300, blank=True, help_text="Short summary for the blog list (optional)")
    body = models.TextField(help_text="HTML allowed, e.g. <p>, <h2>, <ul>, <a>, <strong>")
    featured_image = models.ImageField(upload_to="blog/", blank=True)
    author = models.CharField(max_length=120, default="Xenex Team")
    status = models.CharField(max_length=10, choices=PUBLISH, default="draft")
    published_at = models.DateTimeField(default=timezone.now, help_text="Posts dated in the future stay hidden until then")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-id"]
        verbose_name = "blog post"

    def __str__(self):
        return self.title

    @classmethod
    def public(cls):
        return cls.objects.filter(status="published", published_at__lte=timezone.now())

    @property
    def is_public(self):
        return self.status == "published" and self.published_at <= timezone.now()

    @property
    def summary(self):
        if self.excerpt:
            return self.excerpt
        text = re.sub(r"\s+", " ", strip_tags(self.body)).strip()
        return text if len(text) <= 120 else text[:120].rsplit(" ", 1)[0] + "…"

    @property
    def read_minutes(self):
        return max(1, round(len(strip_tags(self.body).split()) / 200))

    def get_url(self):
        return reverse("blog_detail", args=[self.slug])


class Newsletter(models.Model):
    subject = models.CharField(max_length=200)
    slug = models.SlugField(max_length=210, unique=True)
    content = models.TextField(help_text="HTML allowed")
    status = models.CharField(max_length=10, choices=PUBLISH, default="draft")
    sent_at = models.DateTimeField(default=timezone.now, verbose_name="issue date")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-sent_at", "-id"]
        verbose_name = "newsletter issue"

    def __str__(self):
        return self.subject

    @classmethod
    def public(cls):
        return cls.objects.filter(status="published", sent_at__lte=timezone.now())

    @property
    def summary(self):
        text = re.sub(r"\s+", " ", strip_tags(self.content)).strip()
        return text if len(text) <= 120 else text[:120].rsplit(" ", 1)[0] + "…"

    def get_url(self):
        return reverse("newsletter_detail", args=[self.slug])


# --------------------------------------------------------------------------- submissions

class Enrollment(models.Model):
    STATUS = [("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected"), ("completed", "Completed")]
    EXPERIENCE = [("beginner", "Beginner"), ("intermediate", "Intermediate"), ("advanced", "Advanced"),
                  ("professional", "Professional")]
    MODES = [("online", "Online"), ("physical", "Physical")]

    reference = models.CharField(max_length=24, unique=True, editable=False)
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, blank=True, related_name="enrollments")
    course_name = models.CharField(max_length=190, help_text="Kept even if the course is deleted later")
    full_name = models.CharField(max_length=150)
    father_name = models.CharField(max_length=150, blank=True, verbose_name="father / guardian name")
    email = models.EmailField(max_length=190)
    phone = models.CharField(max_length=40)
    whatsapp = models.CharField(max_length=40, blank=True, verbose_name="WhatsApp")
    city = models.CharField(max_length=100, blank=True)
    education = models.CharField(max_length=190, blank=True, verbose_name="education / qualification")
    experience = models.CharField(max_length=20, choices=EXPERIENCE, blank=True)
    learning_mode = models.CharField(max_length=10, choices=MODES, default="online")
    reason = models.TextField(verbose_name="why they want to join")
    message = models.TextField(blank=True, verbose_name="additional message")
    status = models.CharField(max_length=10, choices=STATUS, default="pending", db_index=True)
    admin_notes = models.TextField(blank=True, verbose_name="internal notes", help_text="Only visible to administrators")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-id"]
        verbose_name = "course enrollment"

    def __str__(self):
        return f"{self.full_name} ({self.course_name})"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = make_reference("ENR")
        if self.course_id and not self.course_name:
            self.course_name = self.course.title
        super().save(*args, **kwargs)


INBOX_STATUS = [("new", "New"), ("read", "Read"), ("in_progress", "In progress"), ("replied", "Replied"),
                ("archived", "Archived")]


class ServiceInquiry(models.Model):
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, blank=True, related_name="inquiries")
    service_name = models.CharField(max_length=150, help_text="Kept even if the service is deleted later")
    name = models.CharField(max_length=150)
    email = models.EmailField(max_length=190)
    phone = models.CharField(max_length=40, blank=True)
    message = models.TextField(verbose_name="project details")
    status = models.CharField(max_length=12, choices=INBOX_STATUS, default="new", db_index=True)
    is_important = models.BooleanField(default=False, verbose_name="important")
    admin_notes = models.TextField(blank=True, verbose_name="internal notes", help_text="Only visible to administrators")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        verbose_name = "service inquiry"
        verbose_name_plural = "service inquiries"

    def __str__(self):
        return f"{self.name} · {self.service_name}"

    def save(self, *args, **kwargs):
        if self.service_id and not self.service_name:
            self.service_name = self.service.name
        super().save(*args, **kwargs)


class ContactMessage(models.Model):
    SUBJECTS = ["General Inquiry", "Services", "Course Enrollment", "Partnership", "Career", "Other"]
    name = models.CharField(max_length=150)
    email = models.EmailField(max_length=190)
    phone = models.CharField(max_length=40, blank=True)
    subject = models.CharField(max_length=190, blank=True)
    message = models.TextField()
    status = models.CharField(max_length=12, choices=INBOX_STATUS, default="new", db_index=True)
    is_important = models.BooleanField(default=False, verbose_name="important")
    admin_notes = models.TextField(blank=True, verbose_name="internal notes", help_text="Only visible to administrators")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.subject or f"Message from {self.name}"


class Subscriber(models.Model):
    STATUS = [("active", "Active"), ("unsubscribed", "Unsubscribed")]
    email = models.EmailField(max_length=190, unique=True)
    status = models.CharField(max_length=12, choices=STATUS, default="active")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.email


class StoredFile(models.Model):
    """Uploaded file kept in the database (Vercel's filesystem is read-only)."""
    name = models.CharField(max_length=255, unique=True)
    content = models.BinaryField()
    content_type = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# Visitor analytics and site-wide extras (see core/site_models.py and core/cms_models.py)
from .site_models import PageView  # noqa: E402,F401
from .cms_models import Announcement, MediaAsset  # noqa: E402,F401
from .settings_models import SiteSettings  # noqa: E402,F401
