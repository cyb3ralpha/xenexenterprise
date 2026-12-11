"""Automated tests for the Xenex dashboard (login, roles, records, administrators).

Run with:  python manage.py test
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from core.models import ContactMessage, Course, Enrollment, Service, ServiceInquiry

from .models import AuditLog, LoginAttempt
from .modules import REGISTRY
from .roles import ROLES, ensure_roles

User = get_user_model()
PASSWORD = "Xn-test-Pass-2026!"


def make_user(username, role=None, superuser=False, staff=True, active=True):
    u = User.objects.create_user(username, f"{username}@example.org", PASSWORD, is_staff=staff,
                                 is_superuser=superuser, is_active=active)
    if role:
        u.groups.add(Group.objects.get(name=role))
    return u


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.root = make_user("root", superuser=True)
        cls.admin = make_user("admin1", "Administrator")
        cls.editor = make_user("editor1", "Editor")
        cls.courses_mgr = make_user("courses1", "Course Manager")
        cls.support = make_user("support1", "Sales & Support")
        cls.viewer = make_user("viewer1", "Viewer")
        cls.service = Service.objects.create(name="Web Development", slug="web-development",
                                             description="Websites and web apps.", is_featured=True)
        cls.course = Course.objects.create(title="Python Programming", slug="python-programming",
                                           description="Learn Python.", price_full=22000, price_per_lesson=7000)
        cls.enrollment = Enrollment.objects.create(course=cls.course, full_name="Sara Khan", email="sara@example.org",
                                                   phone="0300 1234567", reason="I want to learn Python.")
        cls.inquiry = ServiceInquiry.objects.create(service=cls.service, name="Bilal", email="b@example.org",
                                                    message="We need a new company website.")
        cls.msg = ContactMessage.objects.create(name="Hina", email="h@example.org", subject="Partnership", message="Hi there")

    def login(self, user):
        self.client.force_login(user)


class AuthTests(Base):
    def test_login_page_renders_with_xenex_branding(self):
        r = self.client.get(reverse("control:login"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "csrfmiddlewaretoken")
        self.assertContains(r, "xenex-logo-light.png")
        self.assertNotContains(r, "XEVION")

    def test_anonymous_redirected_to_login(self):
        r = self.client.get(reverse("control:overview"))
        self.assertRedirects(r, reverse("control:login") + "?next=" + reverse("control:overview"), fetch_redirect_response=False)

    def test_login_and_logout(self):
        r = self.client.post(reverse("control:login"), {"username": "admin1", "password": PASSWORD})
        self.assertRedirects(r, reverse("control:overview"), fetch_redirect_response=False)
        self.assertTrue(AuditLog.objects.filter(action="login", username="admin1").exists())
        r = self.client.post(reverse("control:logout"))
        self.assertRedirects(r, reverse("control:login"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("control:overview")).status_code, 302)

    def test_logout_requires_post(self):
        self.login(self.admin)
        self.assertEqual(self.client.get(reverse("control:logout")).status_code, 405)

    def test_wrong_password_rejected_and_logged(self):
        r = self.client.post(reverse("control:login"), {"username": "admin1", "password": "wrong"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Incorrect username or password")
        self.assertTrue(AuditLog.objects.filter(action="login_failed", success=False).exists())

    def test_brute_force_lockout(self):
        for _ in range(5):
            self.client.post(reverse("control:login"), {"username": "admin1", "password": "wrong"})
        r = self.client.post(reverse("control:login"), {"username": "admin1", "password": PASSWORD})
        self.assertContains(r, "Too many failed attempts")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_successful_login_clears_failures(self):
        self.client.post(reverse("control:login"), {"username": "admin1", "password": "wrong"})
        self.client.post(reverse("control:login"), {"username": "admin1", "password": PASSWORD})
        self.assertEqual(LoginAttempt.objects.count(), 1)  # only the per-IP counter remains

    def test_non_staff_cannot_log_in(self):
        make_user("member", staff=False)
        r = self.client.post(reverse("control:login"), {"username": "member", "password": PASSWORD})
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(r.status_code, 200)

    def test_inactive_cannot_log_in(self):
        make_user("gone", "Editor", active=False)
        self.client.post(reverse("control:login"), {"username": "gone", "password": PASSWORD})
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_open_redirect_blocked(self):
        r = self.client.post(reverse("control:login"), {"username": "admin1", "password": PASSWORD,
                                                        "next": "https://evil.example.com/"})
        self.assertRedirects(r, reverse("control:overview"), fetch_redirect_response=False)

    def test_csrf_enforced(self):
        c = Client(enforce_csrf_checks=True)
        r = c.post(reverse("control:login"), {"username": "admin1", "password": PASSWORD})
        self.assertEqual(r.status_code, 403)


class RoleTests(Base):
    def test_all_roles_created(self):
        self.assertEqual(set(Group.objects.values_list("name", flat=True)) & set(ROLES), set(ROLES))

    def test_ensure_roles_does_not_override_custom_permissions(self):
        g = Group.objects.get(name="Viewer")
        g.permissions.clear()
        ensure_roles()
        self.assertEqual(g.permissions.count(), 0)

    def test_viewer_can_view_but_not_edit(self):
        self.login(self.viewer)
        self.assertEqual(self.client.get(reverse("control:list", args=["services"])).status_code, 200)
        self.client.post(reverse("control:edit", args=["services", self.service.pk]), {"name": "Hacked"})
        self.service.refresh_from_db()
        self.assertEqual(self.service.name, "Web Development")
        self.assertEqual(self.client.get(reverse("control:add", args=["services"])).status_code, 403)
        self.assertEqual(self.client.post(reverse("control:delete", args=["services", self.service.pk])).status_code, 403)

    def test_editor_cannot_open_submissions_or_admins(self):
        self.login(self.editor)
        for key in ("enrollments", "service-inquiries", "inquiries", "subscribers"):
            self.assertEqual(self.client.get(reverse("control:list", args=[key])).status_code, 403, key)
        self.assertEqual(self.client.get(reverse("control:admins")).status_code, 403)
        self.assertEqual(self.client.get(reverse("control:roles")).status_code, 403)

    def test_course_manager_scope(self):
        self.login(self.courses_mgr)
        self.assertEqual(self.client.get(reverse("control:list", args=["enrollments"])).status_code, 200)
        self.assertEqual(self.client.get(reverse("control:add", args=["courses"])).status_code, 200)
        self.assertEqual(self.client.get(reverse("control:list", args=["blog"])).status_code, 403)
        self.assertEqual(self.client.get(reverse("control:list", args=["inquiries"])).status_code, 403)

    def test_support_can_handle_but_not_delete_inquiries(self):
        self.login(self.support)
        url = reverse("control:edit", args=["service-inquiries", self.inquiry.pk])
        self.client.post(url, {"service": self.service.pk, "status": "replied", "admin_notes": "Called them"})
        self.inquiry.refresh_from_db()
        self.assertEqual(self.inquiry.status, "replied")
        self.assertEqual(self.client.post(reverse("control:delete", args=["service-inquiries", self.inquiry.pk])).status_code, 403)

    def test_sidebar_only_shows_permitted_sections(self):
        self.login(self.editor)
        html = self.client.get(reverse("control:overview")).content.decode()
        self.assertIn(reverse("control:list", args=["services"]), html)
        self.assertNotIn(reverse("control:list", args=["enrollments"]), html)
        self.assertNotIn(reverse("control:admins"), html)

    def test_bulk_action_requires_change_permission(self):
        self.login(self.viewer)
        r = self.client.post(reverse("control:bulk", args=["services"]), {"action": "unpublish", "ids": [self.service.pk]})
        self.assertEqual(r.status_code, 403)
        self.service.refresh_from_db()
        self.assertEqual(self.service.status, "published")

    def test_export_requires_view_permission(self):
        self.login(self.editor)
        self.assertEqual(self.client.get(reverse("control:export", args=["enrollments"])).status_code, 403)

    def test_unknown_module_404(self):
        self.login(self.root)
        self.assertEqual(self.client.get(reverse("control:list", args=["events"])).status_code, 404)


class CrudTests(Base):
    def test_every_module_list_and_forms_render_for_superuser(self):
        self.login(self.root)
        for key, m in REGISTRY.items():
            r = self.client.get(reverse("control:list", args=[key]))
            if m.singleton:  # the settings page opens its one record straight away
                self.assertEqual(r.status_code, 302, key)
                self.assertEqual(self.client.get(r["Location"]).status_code, 200, key)
                continue
            self.assertEqual(r.status_code, 200, key)
            if m.allow_add:
                self.assertEqual(self.client.get(reverse("control:add", args=[key])).status_code, 200, key)
            obj = m.model._default_manager.first()
            if obj:
                self.assertEqual(self.client.get(reverse("control:edit", args=[key, obj.pk])).status_code, 200, key)

    def test_create_edit_delete_service_with_audit(self):
        self.login(self.admin)
        r = self.client.post(reverse("control:add", args=["services"]), {
            "name": "Cloud Computing", "slug": "cloud-computing", "category": "Technology", "icon": "",
            "description": "Cloud-ready infrastructure.", "details": "", "features": "Migration\nDevOps",
            "technologies": "AWS", "status": "draft", "is_featured": "on", "sort_order": "5"})
        obj = Service.objects.get(slug="cloud-computing")
        self.assertRedirects(r, reverse("control:edit", args=["services", obj.pk]), fetch_redirect_response=False)
        self.assertTrue(AuditLog.objects.filter(action="create", object_repr="Cloud Computing").exists())
        self.assertEqual(obj.feature_list(), ["Migration", "DevOps"])
        self.assertEqual(obj.icon_class, "fa-cloud")  # picked automatically from the name
        data = {f: getattr(obj, f) for f in REGISTRY["services"].form_fields}
        data.update(name="Cloud Services", is_featured="on")
        self.client.post(reverse("control:edit", args=["services", obj.pk]), data)
        obj.refresh_from_db()
        self.assertEqual(obj.name, "Cloud Services")
        self.assertIn("Name", AuditLog.objects.filter(action="update").first().metadata["fields"])
        self.client.post(reverse("control:delete", args=["services", obj.pk]))
        self.assertFalse(Service.objects.filter(pk=obj.pk).exists())
        self.assertTrue(AuditLog.objects.filter(action="delete").exists())

    def test_validation_errors_shown(self):
        self.login(self.admin)
        r = self.client.post(reverse("control:add", args=["courses"]), {"title": ""})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Please fix the highlighted problems")
        self.assertEqual(Course.objects.count(), 1)

    def test_search_filter_sort_pagination(self):
        self.login(self.admin)
        for i in range(30):
            Course.objects.create(title=f"Workshop {i}", slug=f"w-{i}", description="d")
        r = self.client.get(reverse("control:list", args=["courses"]), {"q": "Workshop 1", "sort": "-title"})
        self.assertContains(r, "Workshop 19")
        self.assertNotContains(r, "Python Programming")
        r = self.client.get(reverse("control:list", args=["courses"]), {"page": 2})
        self.assertContains(r, "Page 2 of 2")
        r = self.client.get(reverse("control:list", args=["courses"]), {"sort": "password"})  # ignored safely
        self.assertEqual(r.status_code, 200)

    def test_filter_enrollments_by_course(self):
        other = Course.objects.create(title="Other", slug="other", description="d")
        Enrollment.objects.create(course=other, full_name="Not Me", email="n@example.org", phone="0300", reason="r")
        self.login(self.admin)
        r = self.client.get(reverse("control:list", args=["enrollments"]), {"course": self.course.pk})
        self.assertContains(r, "Sara Khan")
        self.assertNotContains(r, "Not Me")

    def test_bulk_unpublish_logged(self):
        self.login(self.admin)
        self.client.post(reverse("control:bulk", args=["services"]), {"action": "unpublish", "ids": [self.service.pk]})
        self.service.refresh_from_db()
        self.assertEqual(self.service.status, "draft")
        self.assertTrue(AuditLog.objects.filter(action="unpublish", object_repr="Web Development").exists())

    def test_bulk_approve_enrollments(self):
        self.login(self.admin)
        self.client.post(reverse("control:bulk", args=["enrollments"]), {"action": "approve", "ids": [self.enrollment.pk]})
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.status, "approved")

    def test_csv_export_escapes_formulas(self):
        self.enrollment.full_name = "=HYPERLINK(\"x\")"
        self.enrollment.save()
        self.login(self.admin)
        r = self.client.get(reverse("control:export", args=["enrollments"]))
        self.assertEqual(r["Content-Type"], "text/csv")
        self.assertIn("xenex-enrollments-", r["Content-Disposition"])
        self.assertIn("'=HYPERLINK", r.content.decode())
        self.assertTrue(AuditLog.objects.filter(action="export").exists())

    def test_submitted_data_not_editable(self):
        self.login(self.admin)
        self.client.post(reverse("control:edit", args=["enrollments", self.enrollment.pk]),
                         {"status": "rejected", "admin_notes": "n", "full_name": "Changed", "course": self.course.pk})
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.full_name, "Sara Khan")
        self.assertEqual(self.enrollment.status, "rejected")

    def test_cannot_add_submissions_by_hand(self):
        self.login(self.root)
        for key in ("enrollments", "service-inquiries", "inquiries"):
            self.assertEqual(self.client.get(reverse("control:add", args=[key])).status_code, 403, key)

    def test_image_upload_validation(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.login(self.admin)
        bad = SimpleUploadedFile("evil.php", b"<?php echo 1; ?>", content_type="application/x-php")
        r = self.client.post(reverse("control:add", args=["blog"]), {
            "title": "P", "slug": "p", "excerpt": "", "body": "<p>x</p>", "featured_image": bad,
            "author": "Xenex Team", "status": "draft", "published_at_0": "2026-12-01", "published_at_1": "10:00"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "invalid-feedback")


class PagesTests(Base):
    def test_overview_shows_real_counts(self):
        self.login(self.admin)
        r = self.client.get(reverse("control:overview"))
        self.assertContains(r, "Needs your attention")
        todo = [t for t in r.context["todo"] if t["label"] == "Course applications"][0]
        self.assertEqual(todo["value"], 1)
        self.assertContains(r, "Sara Khan")

    def test_notifications_and_badges(self):
        self.login(self.admin)
        r = self.client.get(reverse("control:overview"))
        self.assertContains(r, "1 course application")
        self.assertContains(r, "1 new service request")
        self.assertContains(r, "1 new message")

    def test_superuser_creates_administrator(self):
        self.login(self.root)
        r = self.client.post(reverse("control:admin_add"), {
            "username": "newbie", "first_name": "New", "last_name": "Person", "email": "n@example.org",
            "is_active": "on", "role": "Editor", "password1": PASSWORD, "password2": PASSWORD})
        self.assertRedirects(r, reverse("control:admins"), fetch_redirect_response=False)
        u = User.objects.get(username="newbie")
        self.assertTrue(u.is_staff)
        self.assertFalse(u.is_superuser)
        self.assertTrue(u.check_password(PASSWORD))
        self.assertEqual(list(u.groups.values_list("name", flat=True)), ["Editor"])
        e = AuditLog.objects.filter(module="Administrators", action="create").first()
        self.assertNotIn(PASSWORD, str(e.metadata) + e.message)

    def test_weak_password_rejected(self):
        self.login(self.root)
        r = self.client.post(reverse("control:admin_add"), {
            "username": "weak", "email": "w@example.org", "is_active": "on", "role": "Editor",
            "password1": "123", "password2": "123"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="weak").exists())

    def test_administrator_cannot_create_super_admin_or_edit_root(self):
        from django.contrib.auth.models import Permission
        g = Group.objects.get(name="Administrator")
        g.permissions.add(*Permission.objects.filter(codename__in=["view_user", "change_user", "add_user"]))
        self.login(self.admin)
        self.client.post(reverse("control:admin_add"), {
            "username": "sneaky", "email": "s@example.org", "is_active": "on", "role": "Super Administrator",
            "password1": PASSWORD, "password2": PASSWORD})
        self.assertFalse(User.objects.filter(username="sneaky", is_superuser=True).exists())
        self.assertEqual(self.client.get(reverse("control:admin_edit", args=[self.root.pk])).status_code, 403)

    def test_cannot_deactivate_self(self):
        self.login(self.root)
        self.client.post(reverse("control:admin_edit", args=[self.root.pk]), {
            "username": "root", "email": "root@example.org", "role": "Super Administrator"})
        self.root.refresh_from_db()
        self.assertTrue(self.root.is_active)

    def test_roles_matrix_update(self):
        self.login(self.root)
        viewer = Group.objects.get(name="Viewer")
        r = self.client.post(f"{reverse('control:roles')}?role={viewer.pk}", {"perm": []})
        self.assertEqual(r.status_code, 302)
        self.assertFalse(viewer.permissions.filter(codename="view_service").exists())
        self.assertTrue(AuditLog.objects.filter(action="permissions").exists())

    def test_audit_log_read_only_and_filtered(self):
        self.login(self.admin)
        r = self.client.get(reverse("control:audit"))
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "/delete/")
        self.login(self.editor)
        self.assertEqual(self.client.get(reverse("control:audit")).status_code, 403)

    def test_search(self):
        self.login(self.admin)
        r = self.client.get(reverse("control:search"), {"q": "Sara"})
        self.assertContains(r, "Sara Khan")
        self.login(self.editor)  # editors can't see enrollments, so no hit
        r = self.client.get(reverse("control:search"), {"q": "Sara"})
        self.assertNotContains(r, "Sara Khan")

    def test_profile_password_change(self):
        self.login(self.editor)
        r = self.client.post(reverse("control:profile"), {"form": "password", "password1": "N3w-Strong-Pass!",
                                                          "password2": "N3w-Strong-Pass!"})
        self.assertEqual(r.status_code, 302)
        self.editor.refresh_from_db()
        self.assertTrue(self.editor.check_password("N3w-Strong-Pass!"))

    def test_analytics_page(self):
        self.login(self.admin)
        r = self.client.get(reverse("control:analytics"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Course enrollments")


@override_settings(DEBUG=False)
class PublicSafetyTests(Base):
    def test_dashboard_not_indexed_and_maintenance_skips_dashboard(self):
        with self.settings(MAINTENANCE_MODE=True):
            r = self.client.get(reverse("home"))
            self.assertEqual(r.status_code, 503)
            self.assertContains(r, "Xenex will be right back", status_code=503)
            r = self.client.get(reverse("control:login"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'name="robots" content="noindex, nofollow"')


class SingleAdminTests(Base):
    """There is one admin dashboard, at /admin/; old /dashboard/ links redirect to it."""

    def test_admin_url_is_the_dashboard(self):
        self.assertEqual(reverse("control:overview"), "/admin/")
        self.assertEqual(reverse("control:login"), "/admin/login/")

    def test_old_dashboard_links_redirect(self):
        r = self.client.get("/dashboard/m/courses/?status=draft")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], "/admin/m/courses/?status=draft")
