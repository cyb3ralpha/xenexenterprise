"""Registry of dashboard modules.

Each Module describes one kind of record (services, courses, ...): which
columns to list, what can be searched and filtered, the edit form layout and
bulk actions. The generic views in views/crud.py turn this into pages, and
every page checks the matching Django permission (view/add/change/delete).

To add a new section later: define a Module subclass and add it to REGISTRY.
"""
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join
from django.utils.text import capfirst

from core.models import (Announcement, BlogPost, ContactMessage, Course, Enrollment, Newsletter, PageView,
                         Service, ServiceInquiry, SiteSettings, Subscriber)

BADGE = {  # value -> Bootstrap colour used for status badges
    "published": "success", "draft": "secondary", "pending": "warning", "approved": "success",
    "rejected": "danger", "new": "warning", "read": "info", "replied": "success", "archived": "secondary",
    "open": "success", "closed": "danger", "external": "info", "none": "secondary", "scheduled": "primary",
    "completed": "success", "cancelled": "danger", "registered": "primary", "confirmed": "success",
    "attended": "success", "active": "success", "unsubscribed": "secondary", "upcoming": "info",
    "ongoing": "success", "online": "info", "physical": "secondary", "hybrid": "primary",
    "under_review": "info", "shortlisted": "primary", "on_hold": "secondary", "in_progress": "info",
    "info": "info", "success": "success", "warning": "warning",
}


class Module:
    key = ""                 # URL part: /admin/m/<key>/
    model = None
    label = ""               # plural, shown in menus and headings
    singular = ""
    icon = "bi-folder"
    group = ""
    description = ""
    list_display = []        # field names or method names on the module (taking obj)
    title_field = None       # main column (links to the edit page)
    search_fields = []
    list_filters = []        # field names (choices, booleans or foreign keys)
    ordering = None
    fieldsets = []           # [(heading, [field, ...]), ...]
    readonly = []            # fields shown but not editable
    bulk_actions = {}        # key -> (label, {field: value}, audit action)
    export_fields = []
    allow_add = True
    allow_delete = True
    per_page = 25
    labels = {}              # friendlier names for fields, e.g. {"is_active": "Shown on website"}
    readonly_when_editing = []  # fields that can be set when creating but not changed afterwards
    nav_hidden = False       # True = not listed in the sidebar (still reachable by link)
    singleton = False        # True = one settings record: the list page opens it straight away
    inline = None            # optional child records edited on the same page:
                             # {"model", "fields", "label", "help"}

    # ---- permissions
    @property
    def opts(self):
        return self.model._meta

    def perm(self, action):
        return f"{self.opts.app_label}.{action}_{self.opts.model_name}"

    def can(self, user, action):
        if action == "add" and not self.allow_add:
            return False
        if action == "delete" and not self.allow_delete:
            return False
        return user.has_perm(self.perm(action))

    # ---- data
    def get_queryset(self):
        qs = self.model._default_manager.all()
        rel = [f.name for f in self.opts.fields if isinstance(f, models.ForeignKey) and f.name in self.list_display]
        if rel:
            qs = qs.select_related(*rel)
        return qs.order_by(*(self.ordering or self.opts.ordering or ["-pk"]))

    @property
    def form_fields(self):
        return self.form_fields_for(None)

    def form_fields_for(self, obj):
        ro = self.readonly_for(obj)
        fields = []
        for _, names in self.fieldsets:
            fields += [n for n in names if n not in ro]
        return fields

    def field(self, name):
        try:
            return self.opts.get_field(name)
        except Exception:
            return None

    def readonly_for(self, obj):
        return list(self.readonly) + (list(self.readonly_when_editing) if obj is not None else [])

    def column_label(self, name):
        if name in self.labels:
            return self.labels[name]
        method = getattr(self, f"col_{name}", None)
        if method is not None:
            return getattr(method, "label", capfirst(name.replace("_", " ")))
        f = self.field(name)
        return capfirst(f.verbose_name) if f is not None else capfirst(name.replace("_", " "))

    def sortable(self, name):
        f = self.field(name)
        return f is not None and not f.many_to_many and not isinstance(f, (models.TextField, models.FileField))

    def cell(self, obj, name):
        method = getattr(self, f"col_{name}", None)
        if method is not None:
            return method(obj)
        return display_value(obj, self.field(name), name)

    def title(self, obj):
        return str(obj)

    def subtitle(self, obj):
        return ""

    def url(self, name, *args):
        return reverse(f"control:{name}", args=[self.key, *args])

    def view_on_site(self, obj):
        return None

    # hooks
    def object_actions(self, request, obj):
        """Extra buttons on the edit page: [(key, label, icon, style, confirm_text)]."""
        return []

    def object_note(self, obj):
        """Optional guidance box on the edit page: {"where", "fields": [(label, help)], "tip"}."""
        return None

    def run_object_action(self, request, obj, key):
        raise NotImplementedError

    def related_links(self, obj):
        return []


def display_value(obj, field, name):
    value = getattr(obj, name, None)
    if field is None:
        return "" if value is None else str(value)
    if field.choices:
        raw = value
        text = getattr(obj, f"get_{name}_display")()
        return format_html('<span class="badge rounded-pill text-bg-{} badge-status">{}</span>',
                           BADGE.get(raw, "light"), text) if raw else "—"
    if isinstance(field, models.BooleanField):
        return format_html('<i class="bi {}" aria-label="{}"></i>',
                           "bi-check-circle-fill text-success" if value else "bi-dash-circle text-muted",
                           "Yes" if value else "No")
    if isinstance(field, models.ImageField):
        return thumb(value)
    if isinstance(field, models.DateTimeField):
        return timezone.localtime(value).strftime("%d %b %Y, %H:%M") if value else "—"
    if isinstance(field, models.DateField):
        return value.strftime("%d %b %Y") if value else "—"
    if value in (None, ""):
        return "—"
    return str(value)


def thumb(file, size=36, rounded="50%"):
    if not file:
        return format_html('<span class="thumb thumb-empty" style="width:{}px;height:{}px;border-radius:{}"><i class="bi bi-image"></i></span>', size, size, rounded)
    try:
        url = file.url
    except Exception:
        return "—"
    return format_html('<img src="{}" alt="" loading="lazy" class="thumb" style="width:{}px;height:{}px;border-radius:{}">',
                       url, size, size, rounded)


def column(text):
    def deco(fn):
        fn.label = text
        return fn
    return deco


PUBLISH_ACTIONS = {
    "publish": ("Publish", {"status": "published"}, "publish"),
    "unpublish": ("Unpublish (move to draft)", {"status": "draft"}, "unpublish"),
    "archive": ("Archive", {"status": "archived"}, "archive"),
    "restore": ("Restore from archive (as draft)", {"status": "draft"}, "restore"),
}


# --------------------------------------------------------------------------- content

class ServiceModule(Module):
    key, model, label, singular = "services", Service, "Services", "service"
    icon, group = "bi-gear-wide-connected", "Website"
    description = "Published services appear on the Services page and in the menu. Featured ones also show on the homepage."
    list_display = ["name", "category", "is_featured", "inquiries_col", "sort_order", "status"]
    title_field = "name"
    search_fields = ["name", "category", "description"]
    list_filters = ["status", "is_featured", "category"]
    fieldsets = [("Basics", ["name", "slug", "category", "icon", "description"]),
                 ("Details page", ["details", "features", "technologies"]),
                 ("Visibility", ["status", "is_featured", "sort_order"])]
    bulk_actions = {**PUBLISH_ACTIONS,
                    "feature": ("Feature on homepage", {"is_featured": True}, "update"),
                    "unfeature": ("Remove from homepage", {"is_featured": False}, "update")}
    export_fields = ["name", "slug", "category", "is_featured", "status"]

    def get_queryset(self):
        return super().get_queryset().annotate(n_inq=models.Count("inquiries"))

    @column("Inquiries")
    def col_inquiries_col(self, obj):
        n = getattr(obj, "n_inq", None)
        n = obj.inquiries.count() if n is None else n
        return format_html('<a href="{}?service={}">{}</a>', reverse("control:list", args=["service-inquiries"]), obj.pk, n)

    def subtitle(self, obj):
        return obj.category

    def view_on_site(self, obj):
        return obj.get_url() if obj.status == "published" else obj.get_url() + "?preview=1"

    def related_links(self, obj):
        return [(f"Inquiries ({obj.inquiries.count()})",
                 reverse("control:list", args=["service-inquiries"]) + f"?service={obj.pk}", "bi-clipboard-check")]


class CourseModule(Module):
    key, model, label, singular = "courses", Course, "Courses", "course"
    icon, group = "bi-mortarboard", "Website"
    description = "Active courses accept enrollments. Closed courses stay visible but can't be enrolled in. Drafts are hidden."
    list_display = ["title", "duration", "price_full", "sell_online", "enrollments_col", "sort_order", "status"]
    title_field = "title"
    search_fields = ["title", "description", "target_audience"]
    list_filters = ["status", "sell_online"]
    fieldsets = [("Basics", ["title", "slug", "description", "cover_image"]),
                 ("Course information", ["duration", "target_audience", "level", "instructor", "modules", "outcomes"]),
                 ("Fees", ["price_full", "price_per_lesson"]),
                 ("Online Academy", ["sell_online", "online_price", "access_days"]),
                 ("Visibility", ["status", "sort_order"])]
    bulk_actions = {"activate": ("Open for enrollment", {"status": "active"}, "publish"),
                    "close": ("Close enrollment", {"status": "closed"}, "update"),
                    "draft": ("Move to draft (hide)", {"status": "draft"}, "unpublish")}
    export_fields = ["title", "duration", "target_audience", "price_full", "price_per_lesson", "status"]

    def get_queryset(self):
        return super().get_queryset().annotate(n_enr=models.Count("enrollments"))

    @column("Enrollments")
    def col_enrollments_col(self, obj):
        n = getattr(obj, "n_enr", None)
        n = obj.enrollments.count() if n is None else n
        return format_html('<a href="{}?course={}">{}</a>', reverse("control:list", args=["enrollments"]), obj.pk, n)

    def subtitle(self, obj):
        return " · ".join(x for x in (obj.duration, obj.target_audience) if x)

    def view_on_site(self, obj):
        return obj.get_url() + ("?preview=1" if obj.status == "draft" else "")

    def related_links(self, obj):
        return [(f"Enrollments ({obj.enrollments.count()})",
                 reverse("control:list", args=["enrollments"]) + f"?course={obj.pk}", "bi-person-check"),
                (f"Curriculum ({obj.sections.count()} sections, {obj.lessons.count()} lessons)",
                 reverse("control:list", args=["course-sections"]) + f"?course={obj.pk}", "bi-list-ol"),
                ("Orders", reverse("control:list", args=["orders"]) + f"?course={obj.pk}", "bi-receipt")]


class BlogPostModule(Module):
    key, model, label, singular = "blog", BlogPost, "Blog", "blog post"
    icon, group = "bi-journal-richtext", "Website"
    description = "Published posts dated today or earlier appear on the Blog page."
    list_display = ["featured_image", "title", "author", "published_at", "status_col"]
    title_field = "title"
    search_fields = ["title", "excerpt", "body", "author"]
    list_filters = ["status"]
    ordering = ["-published_at"]
    fieldsets = [("Post", ["title", "slug", "excerpt", "body"]),
                 ("Image", ["featured_image"]),
                 ("Publishing", ["author", "status", "published_at"])]
    bulk_actions = PUBLISH_ACTIONS
    export_fields = ["title", "slug", "author", "published_at", "status"]

    @column("Status")
    def col_status_col(self, obj):
        if obj.status == "published" and not obj.is_public:
            when = timezone.localtime(obj.published_at).strftime("%d %b, %H:%M")
            return format_html('<span class="badge rounded-pill text-bg-info badge-status" title="Goes live {}">'
                               '<i class="bi bi-clock"></i> Scheduled</span>', when)
        return display_value(obj, self.field("status"), "status")

    def subtitle(self, obj):
        return timezone.localtime(obj.published_at).strftime("%d %b %Y") if obj.published_at else ""

    def view_on_site(self, obj):
        return obj.get_url() if obj.is_public else obj.get_url() + "?preview=1"


class NewsletterModule(Module):
    key, model, label, singular = "newsletters", Newsletter, "Newsletter", "newsletter issue"
    icon, group = "bi-envelope-open", "Website"
    description = "Published issues appear in the Newsletter Archive on the website."
    list_display = ["subject", "sent_at", "status"]
    title_field = "subject"
    search_fields = ["subject", "content"]
    list_filters = ["status"]
    ordering = ["-sent_at"]
    fieldsets = [("Issue", ["subject", "slug", "content"]), ("Publishing", ["status", "sent_at"])]
    bulk_actions = PUBLISH_ACTIONS
    export_fields = ["subject", "sent_at", "status"]

    def view_on_site(self, obj):
        return obj.get_url() + ("" if obj.status == "published" else "?preview=1")


class AnnouncementModule(Module):
    key, model, label, singular = "announcements", Announcement, "Site banner", "banner"
    icon, group = "bi-megaphone", "Website"
    description = "A strip shown on every public page. The first published banner within its dates is shown."
    list_display = ["message", "style", "starts_at", "ends_at", "status"]
    title_field = "message"
    search_fields = ["message", "link_text"]
    list_filters = ["status", "style"]
    fieldsets = [("Banner", ["message", "link_text", "link_url", "style"]),
                 ("Schedule", ["starts_at", "ends_at"]), ("Visibility", ["status", "sort_order"])]
    bulk_actions = PUBLISH_ACTIONS


class SiteSettingsModule(Module):
    key, model, label, singular = "website-settings", SiteSettings, "Website settings", "website settings"
    icon, group = "bi-sliders", "Settings"
    description = "Company details, contact information, social links and page texts used across the website."
    singleton = True
    allow_add = allow_delete = False
    fieldsets = [
        ("Company", ["company_name", "site_name", "tagline", "footer_text"]),
        ("Contact details", ["phone", "email", "whatsapp", "location", "working_hours"]),
        ("Social media", ["facebook_url", "instagram_url", "linkedin_url", "youtube_url", "x_url", "tiktok_url"]),
        ("Homepage & About page", ["mission_title", "mission", "vision_title", "vision"]),
        ("Search engines (Google)", ["seo_title", "seo_description", "seo_keywords"]),
        ("Privacy policy & Terms", ["privacy_policy", "terms", "legal_updated"]),
        ("Academy payment details", ["bank_name", "bank_title", "bank_account", "bank_iban", "jazzcash_title",
                                     "jazzcash_number", "easypaisa_title", "easypaisa_number"]),
        ("Maintenance", ["maintenance_mode", "maintenance_message"]),
    ]
    readonly = ["legal_updated"]
    section_help = {
        "Social media": "Paste the full link to each profile. Leave a box empty to hide that icon.",
        "Academy payment details": "Shown to students on the checkout page. A method appears only when its "
                                   "number is filled in.",
        "Maintenance": "Use this while you make big changes. Turn it off again to reopen the website.",
        "Privacy policy & Terms": "Edit the text of the Privacy Policy and Terms of Use pages.",
    }

    def title(self, obj):
        return "Website settings"

    def view_on_site(self, obj):
        return "/"


# --------------------------------------------------------------------------- inbox

INBOX_ACTIONS = {"read": ("Mark read", {"status": "read"}, "update"),
                 "unread": ("Mark unread", {"status": "new"}, "update"),
                 "progress": ("Mark in progress", {"status": "in_progress"}, "update"),
                 "important": ("Mark important", {"is_important": True}, "update"),
                 "replied": ("Mark replied", {"status": "replied"}, "update"),
                 "archive": ("Archive", {"status": "archived"}, "update")}


def _reply_link(email, subject):
    from urllib.parse import quote
    return ("Reply by email", f"mailto:{email}?subject={quote('Re: ' + subject)}", "bi-reply")


class EnrollmentModule(Module):
    key, model, label, singular = "enrollments", Enrollment, "Course applications", "course application"
    icon, group = "bi-person-check", "Inbox"
    description = "Enrollment requests from the course pages."
    list_display = ["reference", "full_name", "course", "phone", "learning_mode", "status", "created_at"]
    title_field = "full_name"
    search_fields = ["full_name", "email", "phone", "reference", "city", "course_name"]
    list_filters = ["status", "course", "learning_mode", "experience"]
    readonly = ["reference", "course_name", "full_name", "father_name", "email", "phone", "whatsapp", "city",
                "education", "experience", "learning_mode", "reason", "message", "created_at"]
    fieldsets = [("Review", ["status", "admin_notes"]),
                 ("Course", ["course", "course_name", "learning_mode"]),
                 ("Student", ["full_name", "father_name", "email", "phone", "whatsapp", "city", "education",
                              "experience"]),
                 ("Application", ["reason", "message"]),
                 ("Record", ["reference", "created_at"])]
    allow_add = False
    bulk_actions = {"approve": ("Approve", {"status": "approved"}, "approve"),
                    "reject": ("Reject", {"status": "rejected"}, "reject"),
                    "complete": ("Mark completed", {"status": "completed"}, "update"),
                    "pending": ("Back to pending", {"status": "pending"}, "update")}
    export_fields = ["reference", "course_name", "full_name", "father_name", "email", "phone", "whatsapp", "city",
                     "education", "experience", "learning_mode", "reason", "message", "status", "created_at"]

    def subtitle(self, obj):
        return f"{obj.course_name} · {obj.reference}"

    def related_links(self, obj):
        return [_reply_link(obj.email, f"Your enrollment in {obj.course_name}")]


class ServiceInquiryModule(Module):
    key, model, label, singular = "service-inquiries", ServiceInquiry, "Service requests", "service request"
    icon, group = "bi-clipboard-check", "Inbox"
    description = "Consultation requests from the service pages."
    list_display = ["name", "service", "email", "phone", "is_important", "status", "created_at"]
    title_field = "name"
    search_fields = ["name", "email", "phone", "message", "service_name"]
    list_filters = ["status", "service", "is_important"]
    readonly = ["service_name", "name", "email", "phone", "message", "created_at"]
    fieldsets = [("Inquiry", ["service", "service_name", "name", "email", "phone", "message", "created_at"]),
                 ("Handling", ["status", "is_important", "admin_notes"])]
    allow_add = False
    bulk_actions = INBOX_ACTIONS
    export_fields = ["created_at", "service_name", "name", "email", "phone", "message", "status"]

    def subtitle(self, obj):
        return f"{obj.service_name} · {obj.email}"

    def related_links(self, obj):
        return [_reply_link(obj.email, f"Your inquiry about {obj.service_name}")]


class InquiryModule(Module):
    key, model, label, singular = "inquiries", ContactMessage, "Messages", "message"
    icon, group = "bi-chat-left-text", "Inbox"
    description = "Messages sent through the Contact page."
    list_display = ["subject", "name", "email", "is_important", "status", "created_at"]
    title_field = "subject"
    search_fields = ["name", "email", "phone", "subject", "message"]
    list_filters = ["status", "is_important"]
    readonly = ["name", "email", "phone", "subject", "message", "created_at"]
    fieldsets = [("Message", ["subject", "name", "email", "phone", "message", "created_at"]),
                 ("Handling", ["status", "is_important", "admin_notes"])]
    allow_add = False
    bulk_actions = INBOX_ACTIONS
    export_fields = ["created_at", "name", "email", "phone", "subject", "message", "status"]

    def subtitle(self, obj):
        return f"{obj.name} · {obj.email}"

    def related_links(self, obj):
        return [_reply_link(obj.email, obj.subject or "Your message to Xenex")]


class SubscriberModule(Module):
    key, model, label, singular = "subscribers", Subscriber, "Subscribers", "subscriber"
    icon, group = "bi-envelope-paper", "Inbox"
    description = "Private: never shown on the public website."
    list_display = ["email", "status", "created_at"]
    title_field = "email"
    search_fields = ["email"]
    list_filters = ["status"]
    fieldsets = [("Subscriber", ["email", "status"])]
    bulk_actions = {"unsubscribe": ("Mark unsubscribed", {"status": "unsubscribed"}, "update"),
                    "resubscribe": ("Mark active", {"status": "active"}, "update")}
    export_fields = ["email", "status", "created_at"]


class PageViewModule(Module):
    key, model, label, singular = "visits", PageView, "Visitor log", "visit"
    icon, group = "bi-graph-up", "Reports"
    nav_hidden = True  # reachable from related pages, kept out of the sidebar
    description = "Anonymous page visits (no cookies or IP addresses stored)."
    list_display = ["path", "referrer", "device", "created_at"]
    title_field = "path"
    search_fields = ["path", "referrer"]
    list_filters = ["device"]
    fieldsets = [("Visit", ["path", "referrer", "device"])]
    readonly = ["path", "referrer", "device"]
    allow_add = allow_delete = False
    per_page = 50
    export_fields = ["created_at", "path", "referrer", "device"]


from .academy_modules import (CertificateModule, CourseAccessModule, LessonModule, OrderModule,  # noqa: E402
                              SectionModule, StudentModule)

# Sidebar order follows this list (grouped by each module's `group`).
REGISTRY = {m.key: m for m in (cls() for cls in [
    InquiryModule, ServiceInquiryModule, EnrollmentModule, OrderModule, SubscriberModule,
    ServiceModule, CourseModule, BlogPostModule, NewsletterModule, AnnouncementModule,
    SectionModule, LessonModule, StudentModule, CourseAccessModule, CertificateModule,
    PageViewModule, SiteSettingsModule,
])}


def get_module(key):
    return REGISTRY.get(key)
