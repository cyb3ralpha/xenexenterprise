"""Xenex Academy: the online learning portal.

A student creates an account, buys a course (or enrolls for free), and then
watches its lessons at /academy/. Payments are confirmed by the Xenex team in
the dashboard (bank transfer, JazzCash or Easypaisa); confirming an order
gives the student access straight away.

    Course (core) -> Section -> Lesson
    Student (User + StudentProfile) -> Order -> CourseAccess -> LessonProgress -> Certificate
"""
import re
import secrets
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.models import Course

User = settings.AUTH_USER_MODEL


def _code(prefix, n=4):
    return f"{prefix}-{secrets.token_hex(n).upper()}"


# --------------------------------------------------------------------------- students

class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="student")
    full_name = models.CharField(max_length=150, help_text="Printed on certificates")
    phone = models.CharField(max_length=40, blank=True)
    city = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="joined")

    class Meta:
        ordering = ["-id"]
        verbose_name = "student"

    def __str__(self):
        return self.full_name or self.user.get_username()

    @property
    def email(self):
        return self.user.email


# --------------------------------------------------------------------------- course content

class Section(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="sections")
    title = models.CharField(max_length=190)
    sort_order = models.IntegerField(default=0)

    class Meta:
        ordering = ["course", "sort_order", "id"]
        verbose_name = "course section"

    def __str__(self):
        return f"{self.course.title} · {self.title}"


def video_embed_url(url):
    """Turn a YouTube, Vimeo or Google Drive link into a privacy-friendly embed URL (or None)."""
    url = (url or "").strip()
    if not url:
        return None
    u = urlparse(url)
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    if u.scheme != "https":
        return None
    vid = None
    if host == "youtu.be":
        vid = u.path.strip("/").split("/")[0]
    elif host in ("youtube.com", "youtube-nocookie.com"):
        if u.path == "/watch":
            vid = parse_qs(u.query).get("v", [""])[0]
        else:
            m = re.match(r"^/(embed|shorts|live)/([\w-]+)", u.path)
            vid = m.group(2) if m else None
    if vid is not None:
        return f"https://www.youtube-nocookie.com/embed/{vid}?rel=0&modestbranding=1" if re.fullmatch(r"[\w-]{6,20}", vid) else None
    if host in ("vimeo.com", "player.vimeo.com"):
        m = re.search(r"/(\d{5,12})(?:/([0-9a-f]{6,20}))?", u.path)
        if m:
            return f"https://player.vimeo.com/video/{m.group(1)}" + (f"?h={m.group(2)}" if m.group(2) else "")
        return None
    if host == "drive.google.com":
        m = re.search(r"/file/d/([\w-]{10,})", u.path)
        if m:
            return f"https://drive.google.com/file/d/{m.group(1)}/preview"
        return None
    return None


class Lesson(models.Model):
    KINDS = [("video", "Video lesson"), ("article", "Reading / article")]
    STATUS = [("published", "Published"), ("draft", "Draft")]

    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="lessons")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="lessons", editable=False)
    title = models.CharField(max_length=190)
    slug = models.SlugField(max_length=200, blank=True,
                            help_text="Part of the lesson's web address. Leave empty to create it from the title.")
    kind = models.CharField(max_length=10, choices=KINDS, default="video", verbose_name="type")
    video_url = models.URLField(blank=True, verbose_name="video link",
                                help_text="YouTube (unlisted), Vimeo or Google Drive link. "
                                          "Tip: restrict embedding to your domain in Vimeo/YouTube settings.")
    body = models.TextField(blank=True, verbose_name="lesson notes",
                            help_text="Shown under the video. HTML allowed, e.g. <p>, <h3>, <ul>, <pre>, <a>")
    resources = models.TextField(blank=True, verbose_name="downloads & links",
                                 help_text="One per line as  Title | https://link  (slides, files, labs)")
    duration_minutes = models.PositiveIntegerField(default=0, verbose_name="length (minutes)")
    is_preview = models.BooleanField(default=False, verbose_name="free preview",
                                     help_text="Anyone can watch this lesson without buying the course")
    status = models.CharField(max_length=10, choices=STATUS, default="published")
    sort_order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["section__sort_order", "section_id", "sort_order", "id"]
        constraints = [models.UniqueConstraint(fields=["course", "slug"], name="unique_lesson_slug_per_course")]

    def __str__(self):
        return self.title

    def _taken(self, slug):
        return Lesson.objects.filter(course_id=self.section.course_id, slug=slug).exclude(pk=self.pk).exists()

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.slug and self.section_id and self._taken(self.slug):
            raise ValidationError({"slug": "Another lesson in this course already uses this web address."})

    def save(self, *args, **kwargs):
        from django.utils.text import slugify
        self.course_id = self.section.course_id
        if not self.slug:
            base = slugify(self.title)[:180] or "lesson"
            slug, n = base, 2
            while self._taken(slug):
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def embed_url(self):
        return video_embed_url(self.video_url)

    def resource_list(self):
        out = []
        for line in (self.resources or "").splitlines():
            if not line.strip():
                continue
            title, _, link = line.partition("|")
            link = (link or title).strip()
            if link.startswith(("https://", "http://")):
                out.append({"title": title.strip() if _ else link, "url": link})
        return out

    def get_url(self):
        return reverse("academy:lesson", args=[self.course.slug, self.slug])


# --------------------------------------------------------------------------- purchases and access

class Order(models.Model):
    STATUS = [("pending", "Awaiting payment check"), ("paid", "Paid, access given"),
              ("rejected", "Rejected"), ("refunded", "Refunded")]
    METHODS = [("bank", "Bank transfer"), ("jazzcash", "JazzCash"), ("easypaisa", "Easypaisa"),
               ("free", "Free enrollment"), ("other", "Other / in person")]

    reference = models.CharField(max_length=24, unique=True, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="orders", verbose_name="student")
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, related_name="orders")
    course_title = models.CharField(max_length=190, help_text="Kept even if the course is deleted later")
    amount = models.DecimalField(max_digits=10, decimal_places=0, default=0, verbose_name="amount (Rs.)")
    method = models.CharField(max_length=12, choices=METHODS, default="bank", verbose_name="payment method")
    payer_name = models.CharField(max_length=150, blank=True, verbose_name="paid from (account name)")
    transaction_id = models.CharField(max_length=80, blank=True, verbose_name="transaction ID / reference")
    note = models.TextField(blank=True, verbose_name="note from student")
    status = models.CharField(max_length=10, choices=STATUS, default="pending", db_index=True)
    admin_notes = models.TextField(blank=True, verbose_name="internal notes", help_text="Only visible to administrators")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="ordered")
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name="confirmed")

    class Meta:
        ordering = ["-id"]
        verbose_name = "course order"

    def __str__(self):
        return f"{self.reference} · {self.course_title}"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = _code("ORD", 3)
        if self.course_id and not self.course_title:
            self.course_title = self.course.title
        if self.status == "paid" and not self.paid_at:
            self.paid_at = timezone.now()
        super().save(*args, **kwargs)
        self.sync_access()

    def sync_access(self):
        """Paid orders give access to the course; any other status takes access from this order away."""
        if self.status == "paid" and self.course_id:
            grant_access(self.user, self.course, order=self, source="purchase")
        else:
            CourseAccess.objects.filter(order=self, is_active=True).update(is_active=False)


class CourseAccess(models.Model):
    SOURCES = [("purchase", "Purchase"), ("free", "Free course"), ("manual", "Given by admin")]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="course_access", verbose_name="student")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="access")
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name="access")
    source = models.CharField(max_length=10, choices=SOURCES, default="manual")
    is_active = models.BooleanField(default=True, verbose_name="active")
    granted_at = models.DateTimeField(default=timezone.now, verbose_name="given on")
    expires_at = models.DateTimeField(null=True, blank=True, verbose_name="expires",
                                      help_text="Leave empty for lifetime access")

    class Meta:
        ordering = ["-granted_at"]
        verbose_name = "course access"
        verbose_name_plural = "course access"
        constraints = [models.UniqueConstraint(fields=["user", "course"], name="unique_access_per_course")]

    def __str__(self):
        return f"{self.user} → {self.course}"

    @property
    def is_valid(self):
        return self.is_active and (self.expires_at is None or self.expires_at > timezone.now())


def grant_access(user, course, order=None, source="manual"):
    days = course.access_days or 0
    expires = timezone.now() + timedelta(days=days) if days else None
    access, created = CourseAccess.objects.get_or_create(
        user=user, course=course, defaults={"order": order, "source": source, "expires_at": expires})
    if not created and not access.is_valid:
        access.is_active, access.granted_at, access.expires_at = True, timezone.now(), expires
        access.order, access.source = order or access.order, source
        access.save()
    elif not created and order is not None and access.order_id is None:
        access.order = order
        access.save(update_fields=["order"])
    return access


def has_access(user, course):
    if not user.is_authenticated:
        return False
    if user.is_staff and user.has_perm("academy.view_lesson"):
        return True  # team members can review every course
    a = CourseAccess.objects.filter(user=user, course=course).first()
    return bool(a and a.is_valid)


# --------------------------------------------------------------------------- learning

class LessonProgress(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="lesson_progress")
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="progress")
    completed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "lesson"], name="unique_progress")]


class Certificate(models.Model):
    code = models.CharField(max_length=24, unique=True, editable=False, verbose_name="certificate ID")
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="certificates",
                             verbose_name="student")
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, related_name="certificates")
    student_name = models.CharField(max_length=150)
    course_title = models.CharField(max_length=190)
    issued_at = models.DateTimeField(default=timezone.now, verbose_name="issued")
    is_revoked = models.BooleanField(default=False, verbose_name="revoked")

    class Meta:
        ordering = ["-issued_at"]
        constraints = [models.UniqueConstraint(fields=["user", "course"], name="unique_certificate")]

    def __str__(self):
        return f"{self.code} · {self.student_name}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = _code("XNX", 4)
        super().save(*args, **kwargs)

    def get_url(self):
        return reverse("academy:certificate", args=[self.code])
