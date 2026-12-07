"""Dashboard sections for Xenex Academy (online courses, students, orders, certificates)."""
from django.db import models
from django.urls import reverse
from django.utils.html import format_html

from academy.models import Certificate, CourseAccess, Lesson, Order, Section, StudentProfile

from .modules import Module, column


class SectionModule(Module):
    key, model, label, singular = "course-sections", Section, "Lessons", "course section"
    icon, group = "bi-list-ol", "Academy"
    description = ("Online courses are split into sections (chapters). Open or add a section, then add its lessons "
                   "below it: a title and a video link are enough. Click a section's lesson count to add notes and downloads.")
    list_display = ["title", "course", "lessons_col", "sort_order"]
    title_field = "title"
    search_fields = ["title", "course__title"]
    list_filters = ["course"]
    ordering = ["course__sort_order", "course_id", "sort_order", "id"]
    fieldsets = [("Section", ["course", "title", "sort_order"])]
    inline = {"model": Lesson, "fields": ["title", "slug", "kind", "video_url", "duration_minutes", "is_preview",
                                          "sort_order", "status"],
              "label": "Lessons in this section",
              "help": "Quick add: a title and video link are enough (the web address is created from the title). Open a lesson on the Lessons page to add notes and downloads."}

    def get_queryset(self):
        return super().get_queryset().select_related("course").annotate(n=models.Count("lessons"))

    @column("Lessons")
    def col_lessons_col(self, obj):
        n = getattr(obj, "n", None)
        return format_html('<a href="{}?section={}">{}</a>', reverse("control:list", args=["lessons"]), obj.pk,
                           obj.lessons.count() if n is None else n)

    def subtitle(self, obj):
        return obj.course.title

    def view_on_site(self, obj):
        return reverse("academy:course", args=[obj.course.slug]) if obj.course.sell_online else None

    def related_links(self, obj):
        return [("Add notes & downloads to these lessons", reverse("control:list", args=["lessons"]) + f"?section={obj.pk}",
                 "bi-journal-text")]


class LessonModule(Module):
    key, model, label, singular = "lessons", Lesson, "All lessons", "lesson"
    icon, group = "bi-play-btn", "Academy"
    nav_hidden = True  # reachable from related pages, kept out of the sidebar
    description = "Videos and reading for each course. Only students who bought the course can open them, except free previews."
    list_display = ["title", "course", "section", "kind", "duration_minutes", "is_preview", "status"]
    title_field = "title"
    search_fields = ["title", "body", "course__title", "section__title"]
    list_filters = ["course", "section", "kind", "is_preview", "status"]
    ordering = ["course_id", "section__sort_order", "section_id", "sort_order", "id"]
    fieldsets = [("Lesson", ["section", "title", "slug", "kind", "duration_minutes"]),
                 ("Video", ["video_url"]),
                 ("Notes & downloads", ["body", "resources"]),
                 ("Visibility", ["status", "is_preview", "sort_order"])]
    bulk_actions = {"publish": ("Publish", {"status": "published"}, "publish"),
                    "draft": ("Move to draft (hide)", {"status": "draft"}, "unpublish"),
                    "preview": ("Make free preview", {"is_preview": True}, "update"),
                    "unpreview": ("Remove free preview", {"is_preview": False}, "update")}
    export_fields = ["title", "slug", "kind", "duration_minutes", "is_preview", "status"]

    def get_queryset(self):
        return super().get_queryset().select_related("course", "section")

    def subtitle(self, obj):
        return f"{obj.course.title} · {obj.section.title}"

    def view_on_site(self, obj):
        return obj.get_url() if obj.course.sell_online else None

    def object_note(self, obj):
        return {"where": "Video links",
                "fields": [("YouTube", "Upload as Unlisted, then paste the link, e.g. https://youtu.be/abc123"),
                           ("Vimeo", "Best protection: set Privacy → Embed → Specific domains → your website"),
                           ("Google Drive", "Share the file as “Anyone with the link”, then paste the link")],
                "tip": "Students see a checkmark for each lesson they finish and get a certificate at 100%."}


class OrderModule(Module):
    key, model, label, singular = "orders", Order, "Payments", "order"
    icon, group = "bi-receipt", "Inbox"
    description = ("Students pay by bank transfer, JazzCash or Easypaisa and enter the transaction ID. Check the payment "
                   "arrived, then set the order to “Paid”. The student gets access to the course immediately.")
    list_display = ["reference", "user", "course", "amount", "transaction_id", "status", "created_at"]
    title_field = "reference"
    search_fields = ["reference", "transaction_id", "payer_name", "user__email", "user__student__full_name",
                     "course_title"]
    list_filters = ["status", "method", "course"]
    readonly = ["reference", "user", "course_title", "amount", "method", "payer_name", "transaction_id", "note",
                "created_at", "paid_at"]
    fieldsets = [("Payment check", ["status", "admin_notes"]),
                 ("Payment", ["amount", "method", "payer_name", "transaction_id", "note"]),
                 ("Order", ["reference", "user", "course_title", "created_at", "paid_at"])]
    allow_add = False
    bulk_actions = {"paid": ("Confirm payment & give access", {"status": "paid"}, "approve"),
                    "reject": ("Reject", {"status": "rejected"}, "reject"),
                    "refund": ("Refunded (remove access)", {"status": "refunded"}, "update")}
    export_fields = ["reference", "course_title", "amount", "method", "payer_name", "transaction_id", "status",
                     "created_at", "paid_at"]

    def get_queryset(self):
        return super().get_queryset().select_related("user", "user__student", "course")

    def title(self, obj):
        return f"Order {obj.reference}"

    def subtitle(self, obj):
        return f"{obj.course_title} · Rs. {obj.amount:,.0f}"

    def after_bulk(self, request, action, ids):
        from academy.views import notify_student_paid
        from django.utils import timezone
        for o in Order.objects.filter(pk__in=ids).select_related("user", "course"):
            if o.status == "paid" and not o.paid_at:
                o.paid_at = timezone.now()
                Order.objects.filter(pk=o.pk).update(paid_at=o.paid_at)
                notify_student_paid(o, request)
            o.sync_access()

    def object_actions(self, request, obj):
        if obj.status == "pending":
            return [("confirm", "Confirm payment & give access", "bi-check2-circle", "success",
                     "Confirm you have received this payment?")]
        return []

    def run_object_action(self, request, obj, key):
        from academy.views import notify_student_paid
        obj.status = "paid"
        obj.save()
        notify_student_paid(obj, request)
        from . import audit
        audit.record(request, "approve", obj=obj, module=self.label, message="Payment confirmed")
        return f"Payment confirmed. {obj.user} now has access to {obj.course_title}."

    def related_links(self, obj):
        links = [("Student's course access", reverse("control:list", args=["course-access"]) + f"?user={obj.user_id}",
                  "bi-key")]
        if obj.user.email:
            from urllib.parse import quote
            links.append(("Email the student", f"mailto:{obj.user.email}?subject={quote('Your order ' + obj.reference)}",
                          "bi-reply"))
        return links


class CourseAccessModule(Module):
    key, model, label, singular = "course-access", CourseAccess, "Course access", "access"
    icon, group = "bi-key", "Academy"
    description = ("Who can open which course. Paid orders add access automatically; you can also give a course to a "
                   "student here (for example after a cash payment or as a scholarship).")
    list_display = ["user", "course", "source", "granted_at", "expires_at", "is_active"]
    title_field = "user"
    search_fields = ["user__email", "user__student__full_name", "course__title"]
    list_filters = ["course", "source", "is_active", "user"]
    fieldsets = [("Access", ["user", "course", "source", "is_active", "expires_at"])]
    readonly_when_editing = ["user", "course"]
    bulk_actions = {"revoke": ("Remove access", {"is_active": False}, "update"),
                    "restore": ("Give access again", {"is_active": True}, "update")}
    export_fields = ["source", "granted_at", "expires_at", "is_active"]

    def get_queryset(self):
        return super().get_queryset().select_related("user", "course")


class StudentModule(Module):
    key, model, label, singular = "students", StudentProfile, "Students", "student"
    icon, group = "bi-people", "Academy"
    description = "Academy accounts. Students sign up themselves at /academy/register/; they can't open this dashboard."
    list_display = ["full_name", "email_col", "phone", "courses_col", "created_at"]
    title_field = "full_name"
    search_fields = ["full_name", "user__email", "phone", "city"]
    list_filters = []
    fieldsets = [("Student", ["full_name", "phone", "city"])]
    allow_add = False
    export_fields = ["full_name", "phone", "city", "created_at"]

    def get_queryset(self):
        return (super().get_queryset().select_related("user")
                .annotate(n=models.Count("user__course_access", filter=models.Q(user__course_access__is_active=True))))

    @column("Email")
    def col_email_col(self, obj):
        return obj.user.email

    @column("Courses")
    def col_courses_col(self, obj):
        return format_html('<a href="{}?user={}">{}</a>', reverse("control:list", args=["course-access"]),
                           obj.user_id, getattr(obj, "n", 0))

    def subtitle(self, obj):
        return obj.user.email

    def related_links(self, obj):
        return [("Course access", reverse("control:list", args=["course-access"]) + f"?user={obj.user_id}", "bi-key"),
                ("Orders", reverse("control:list", args=["orders"]) + f"?q={obj.user.email}", "bi-receipt")]


class CertificateModule(Module):
    key, model, label, singular = "certificates", Certificate, "Certificates", "certificate"
    icon, group = "bi-award", "Academy"
    description = "Issued automatically when a student completes every lesson. Anyone can verify one at its public link."
    list_display = ["code", "student_name", "course_title", "issued_at", "is_revoked"]
    title_field = "code"
    search_fields = ["code", "student_name", "course_title"]
    list_filters = ["is_revoked", "course"]
    readonly = ["code", "issued_at"]
    fieldsets = [("Certificate", ["code", "student_name", "course_title", "issued_at", "is_revoked"])]
    allow_add = False
    bulk_actions = {"revoke": ("Revoke", {"is_revoked": True}, "update"),
                    "unrevoke": ("Restore", {"is_revoked": False}, "update")}
    export_fields = ["code", "student_name", "course_title", "issued_at", "is_revoked"]

    def view_on_site(self, obj):
        return obj.get_url()


ACADEMY_MODULES = [SectionModule, LessonModule, OrderModule, CourseAccessModule, StudentModule, CertificateModule]
