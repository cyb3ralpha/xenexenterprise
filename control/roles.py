"""Dashboard roles (Django groups) and their default permissions.

Roles are created automatically after migrations. A role's permissions are
only filled in when the role is first created, so changes made later on the
Roles & permissions page are never overwritten.
"""
import logging

log = logging.getLogger(__name__)

ALL = ("view", "add", "change", "delete")
VIEW = ("view",)
EDIT = ("view", "add", "change")

# model label -> module group (used to build the defaults below)
CONTENT = ["core.service", "core.course", "core.blogpost", "core.newsletter", "core.announcement", "core.mediaasset"]
INBOX = ["core.enrollment", "core.serviceinquiry", "core.contactmessage"]
SUBSCRIBERS = ["core.subscriber"]
ANALYTICS = ["core.pageview"]
ACADEMY = ["academy.section", "academy.lesson", "academy.courseaccess", "academy.studentprofile",
           "academy.certificate", "academy.order"]
ACADEMY_CONTENT = ["academy.section", "academy.lesson"]
AUDIT = ["control.auditlog"]
SETTINGS = ["core.sitesettings"]
EDIT_SETTINGS = ("view", "change")

ROLES = {
    "Super Administrator": "__all__",
    "Administrator": {
        **{m: ALL for m in CONTENT + INBOX + SUBSCRIBERS + ACADEMY},
        **{m: VIEW for m in ANALYTICS + AUDIT},
        **{m: EDIT_SETTINGS for m in SETTINGS},
    },
    "Editor": {**{m: EDIT for m in CONTENT + ACADEMY_CONTENT}, **{m: VIEW for m in ANALYTICS},
               **{m: EDIT_SETTINGS for m in SETTINGS}},
    "Course Manager": {"core.course": ALL, "core.enrollment": ALL, "core.service": VIEW,
                       **{m: ALL for m in ACADEMY}},
    "Sales & Support": {**{m: ("view", "change") for m in INBOX}, "core.subscriber": VIEW,
                        "core.service": VIEW, "core.course": VIEW,
                        "academy.order": ("view", "change"), "academy.studentprofile": VIEW,
                        "academy.courseaccess": VIEW},
    "Viewer": {m: VIEW for m in CONTENT + INBOX + ACADEMY + SETTINGS},
}

ROLE_DESCRIPTIONS = {
    "Super Administrator": "Full access, including administrators, roles and system settings.",
    "Administrator": "Manages all website content and submissions. Cannot manage administrators.",
    "Editor": "Creates and edits services, courses, blog posts, newsletter issues and banners.",
    "Course Manager": "Manages courses, enrollments and the online Academy (lessons, orders, students).",
    "Sales & Support": "Handles inquiries, enrollments, contact messages and confirms Academy payments.",
    "Viewer": "Read-only access to content and submissions.",
}


def permissions_for(spec):
    from django.contrib.auth.models import Permission

    if spec == "__all__":
        return list(Permission.objects.all())
    perms = []
    for label, actions in spec.items():
        app_label, model = label.split(".")
        codenames = [f"{a}_{model}" for a in actions]
        perms += list(Permission.objects.filter(content_type__app_label=app_label, codename__in=codenames))
    return perms


def ensure_roles(sender=None, **kwargs):
    """post_migrate handler: create any missing roles with their default permissions."""
    try:
        from django.contrib.auth.models import Group
        for name, spec in ROLES.items():
            group, created = Group.objects.get_or_create(name=name)
            if created or (name == "Super Administrator"):
                group.permissions.add(*permissions_for(spec))
        _grant_new_models(Group)
    except Exception:
        log.warning("Could not set up dashboard roles", exc_info=True)


# Models added after the first release. Existing roles get their default permissions for these once:
# only while no role holds any permission on the model yet (so later changes on the Roles page stay).
ADDED_LATER = SETTINGS


def _grant_new_models(Group):
    from django.contrib.auth.models import Permission
    from django.contrib.contenttypes.models import ContentType

    for label in ADDED_LATER:
        app_label, model = label.split(".")
        ct = ContentType.objects.filter(app_label=app_label, model=model).first()
        if ct is None:
            continue
        perms = Permission.objects.filter(content_type=ct)
        if Group.objects.exclude(name="Super Administrator").filter(permissions__in=perms).exists():
            continue
        for name, spec in ROLES.items():
            if spec == "__all__" or label not in spec:
                continue
            group = Group.objects.filter(name=name).first()
            if group:
                group.permissions.add(*permissions_for({label: spec[label]}))


def role_of(user):
    if user.is_superuser:
        return "Super Administrator"
    names = list(user.groups.values_list("name", flat=True))
    for name in ROLES:
        if name in names:
            return name
    return names[0] if names else "No role"


def grant_to_existing_roles(apps, labels):
    """Migration helper: give roles that already exist their default permissions for `labels`."""
    from django.contrib.auth.management import create_permissions

    for app_config in apps.get_app_configs():
        app_config.models_module = True
        create_permissions(app_config, apps=apps, verbosity=0)
        app_config.models_module = None
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    for name, spec in ROLES.items():
        group = Group.objects.filter(name=name).first()
        if group is None:
            continue
        for label in labels:
            app_label, model = label.split(".")
            actions = ALL if spec == "__all__" else spec.get(label)
            if not actions:
                continue
            group.permissions.add(*Permission.objects.filter(
                content_type__app_label=app_label, codename__in=[f"{a}_{model}" for a in actions]))
