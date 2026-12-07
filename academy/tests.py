from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Course

from .models import Certificate, CourseAccess, Lesson, LessonProgress, Order, Section, video_embed_url

User = get_user_model()
PW = "Str0ng-pass-phrase!"


class AcademyTestCase(TestCase):
    def setUp(self):
        self.course = Course.objects.create(title="Ethical Hacking", slug="ethical-hacking", description="Learn.",
                                            price_full=15000, sell_online=True, status="active")
        s1 = Section.objects.create(course=self.course, title="Basics", sort_order=1)
        s2 = Section.objects.create(course=self.course, title="Labs", sort_order=2)
        self.l1 = Lesson.objects.create(section=s1, title="Welcome", is_preview=True,
                                        video_url="https://youtu.be/dQw4w9WgXcQ")
        self.l2 = Lesson.objects.create(section=s1, title="Recon")
        self.l3 = Lesson.objects.create(section=s2, title="Exploit lab", kind="article", body="<p>Do it</p>")
        self.draft = Lesson.objects.create(section=s2, title="Unfinished", status="draft")

    def register(self, email="ali@example.com", name="Ali Khan"):
        return self.client.post(reverse("academy:register"), {
            "full_name": name, "email": email, "phone": "0300", "password1": PW, "password2": PW, "agree": "1"})

    def student(self, email="ali@example.com"):
        self.register(email)
        return User.objects.get(email=email)


class AccountTests(AcademyTestCase):
    def test_register_logs_in_and_creates_profile(self):
        r = self.register()
        self.assertRedirects(r, reverse("academy:dashboard"))
        u = User.objects.get(email="ali@example.com")
        self.assertFalse(u.is_staff)
        self.assertEqual(u.student.full_name, "Ali Khan")
        self.assertContains(self.client.get(reverse("academy:dashboard")), "Welcome back, Ali Khan")

    def test_duplicate_email_rejected(self):
        self.register()
        self.client.logout()
        r = self.register(email="ALI@example.com")
        self.assertContains(r, "already exists")
        self.assertEqual(User.objects.filter(email__iexact="ali@example.com").count(), 1)

    def test_login_and_logout(self):
        self.register()
        self.client.post(reverse("academy:logout"))
        r = self.client.post(reverse("academy:login"), {"email": "ali@example.com", "password": PW})
        self.assertRedirects(r, reverse("academy:dashboard"))

    def test_wrong_password(self):
        self.register()
        self.client.post(reverse("academy:logout"))
        r = self.client.post(reverse("academy:login"), {"email": "ali@example.com", "password": "nope"})
        self.assertContains(r, "incorrect")

    def test_staff_cannot_sign_in_through_student_login(self):
        User.objects.create_user("boss", "boss@example.com", PW, is_staff=True)
        r = self.client.post(reverse("academy:login"), {"email": "boss@example.com", "password": PW})
        self.assertRedirects(r, reverse("control:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_students_cannot_open_dashboard(self):
        self.register()
        r = self.client.get(reverse("control:overview"))
        self.assertEqual(r.status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_next_redirect_is_safe(self):
        self.register()
        self.client.post(reverse("academy:logout"))
        r = self.client.post(reverse("academy:login"),
                             {"email": "ali@example.com", "password": PW, "next": "https://evil.example/"})
        self.assertRedirects(r, reverse("academy:dashboard"))

    def test_portal_requires_login(self):
        self.assertContains(self.client.get(reverse("academy:dashboard")), "Ethical Hacking")  # public catalog
        for name in ("orders", "account", "certificates"):
            r = self.client.get(reverse(f"academy:{name}"))
            self.assertEqual(r.status_code, 302, name)
            self.assertIn(reverse("academy:login"), r["Location"])

    def test_password_reset_only_for_students(self):
        self.register()
        User.objects.create_user("boss", "boss@example.com", PW, is_staff=True)
        self.client.post(reverse("academy:logout"))
        self.client.post(reverse("academy:password_reset"), {"email": "boss@example.com"})
        self.assertEqual(len(mail.outbox), 0)
        self.client.post(reverse("academy:password_reset"), {"email": "ali@example.com"})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/academy/password-reset/", mail.outbox[0].body)


class AccessTests(AcademyTestCase):
    def test_course_page_public_and_lessons_locked(self):
        r = self.client.get(reverse("academy:course", args=["ethical-hacking"]))
        self.assertContains(r, "Buy this course")
        self.assertContains(r, "fa-lock")
        self.assertNotContains(r, "Unfinished")

    def test_preview_lesson_open_to_everyone(self):
        r = self.client.get(self.l1.get_url())
        self.assertContains(r, "youtube-nocookie.com/embed/dQw4w9WgXcQ")

    def test_paid_lesson_needs_access(self):
        r = self.client.get(self.l2.get_url())
        self.assertIn(reverse("academy:login"), r["Location"])
        self.student()
        r = self.client.get(self.l2.get_url())
        self.assertRedirects(r, reverse("academy:course", args=["ethical-hacking"]))

    def test_draft_lesson_hidden(self):
        u = self.student()
        CourseAccess.objects.create(user=u, course=self.course)
        self.assertEqual(self.client.get(self.draft.get_url()).status_code, 404)

    def test_course_not_in_academy_404(self):
        Course.objects.create(title="Offline", slug="offline", description="x")
        self.assertEqual(self.client.get(reverse("academy:course", args=["offline"])).status_code, 404)


class CheckoutTests(AcademyTestCase):
    def checkout(self):
        return self.client.post(reverse("academy:checkout", args=["ethical-hacking"]), {
            "method": "other", "payer_name": "Ali Khan", "transaction_id": "TX998877", "note": ""})

    def test_checkout_creates_pending_order_without_access(self):
        u = self.student()
        r = self.checkout()
        order = Order.objects.get(user=u)
        self.assertRedirects(r, reverse("academy:order", args=[order.reference]))
        self.assertEqual(order.status, "pending")
        self.assertEqual(order.amount, 15000)
        self.assertFalse(CourseAccess.objects.filter(user=u).exists())
        # a second visit to checkout shows the pending order instead of a new one
        r = self.client.get(reverse("academy:checkout", args=["ethical-hacking"]))
        self.assertRedirects(r, reverse("academy:order", args=[order.reference]))

    def test_paid_order_gives_access_and_refund_removes_it(self):
        u = self.student()
        self.checkout()
        order = Order.objects.get(user=u)
        order.status = "paid"
        order.save()
        self.assertTrue(CourseAccess.objects.get(user=u).is_valid)
        self.assertEqual(self.client.get(self.l2.get_url()).status_code, 200)
        order.status = "refunded"
        order.save()
        self.assertFalse(CourseAccess.objects.get(user=u).is_valid)
        self.assertEqual(self.client.get(self.l2.get_url()).status_code, 302)

    def test_dashboard_bulk_confirm_gives_access(self):
        u = self.student()
        self.checkout()
        order = Order.objects.get(user=u)
        admin = User.objects.create_superuser("admin", "a@example.com", PW)
        c = self.client_class()
        c.force_login(admin)
        r = c.post(reverse("control:bulk", args=["orders"]), {"action": "paid", "ids": [order.pk]})
        self.assertEqual(r.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, "paid")
        self.assertIsNotNone(order.paid_at)
        self.assertTrue(CourseAccess.objects.get(user=u, course=self.course).is_valid)

    def test_dashboard_confirm_button(self):
        u = self.student()
        self.checkout()
        order = Order.objects.get(user=u)
        admin = User.objects.create_superuser("admin", "a@example.com", PW)
        c = self.client_class()
        c.force_login(admin)
        c.post(reverse("control:object_action", args=["orders", order.pk, "confirm"]))
        self.assertTrue(CourseAccess.objects.get(user=u).is_valid)

    def test_sales_role_can_confirm_orders(self):
        sales = User.objects.create_user("sales", "s@example.com", PW, is_staff=True)
        sales.groups.add(Group.objects.get(name="Sales & Support"))
        c = self.client_class()
        c.force_login(sales)
        self.assertEqual(c.get(reverse("control:list", args=["orders"])).status_code, 200)
        self.assertEqual(c.get(reverse("control:list", args=["lessons"])).status_code, 403)

    def test_free_course(self):
        self.course.online_price = 0
        self.course.save()
        u = self.student()
        self.client.post(reverse("academy:checkout", args=["ethical-hacking"]))
        self.assertTrue(CourseAccess.objects.get(user=u).is_valid)

    def test_cannot_view_someone_elses_order(self):
        self.student()
        self.checkout()
        ref = Order.objects.get().reference
        self.client.post(reverse("academy:logout"))
        self.student("other@example.com")
        self.assertEqual(self.client.get(reverse("academy:order", args=[ref])).status_code, 404)

    def test_checkout_validates_transaction_id(self):
        self.student()
        r = self.client.post(reverse("academy:checkout", args=["ethical-hacking"]),
                             {"method": "other", "payer_name": "Ali", "transaction_id": ""})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Order.objects.exists())


class ProgressTests(AcademyTestCase):
    def test_completing_every_lesson_issues_certificate(self):
        u = self.student()
        CourseAccess.objects.create(user=u, course=self.course)
        for les in (self.l1, self.l2):
            self.client.post(reverse("academy:complete", args=["ethical-hacking", les.slug]))
        self.assertEqual(LessonProgress.objects.filter(user=u).count(), 2)
        self.assertFalse(Certificate.objects.exists())
        r = self.client.post(reverse("academy:complete", args=["ethical-hacking", self.l3.slug]))
        cert = Certificate.objects.get(user=u)
        self.assertRedirects(r, cert.get_url())
        self.assertEqual(cert.student_name, "Ali Khan")
        # anyone can verify it
        self.client.post(reverse("academy:logout"))
        self.assertContains(self.client.get(cert.get_url()), "Ali Khan")

    def test_cannot_complete_without_access(self):
        self.student()
        r = self.client.post(reverse("academy:complete", args=["ethical-hacking", self.l2.slug]))
        self.assertEqual(r.status_code, 404)
        self.assertFalse(LessonProgress.objects.exists())

    def test_access_expiry(self):
        from datetime import timedelta

        from django.utils import timezone
        u = self.student()
        CourseAccess.objects.create(user=u, course=self.course, expires_at=timezone.now() - timedelta(days=1))
        self.assertEqual(self.client.get(self.l2.get_url()).status_code, 302)


class LessonModelTests(AcademyTestCase):
    def test_slug_auto_and_unique_per_course(self):
        self.assertEqual(self.l1.slug, "welcome")
        dup = Lesson.objects.create(section=self.l1.section, title="Welcome")
        self.assertEqual(dup.slug, "welcome-2")
        self.assertEqual(dup.course, self.course)

    def test_video_embed_urls(self):
        self.assertEqual(video_embed_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
                         "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?rel=0&modestbranding=1")
        self.assertEqual(video_embed_url("https://vimeo.com/123456789"), "https://player.vimeo.com/video/123456789")
        self.assertEqual(video_embed_url("https://drive.google.com/file/d/1AbCdEfGhIjK/view?usp=sharing"),
                         "https://drive.google.com/file/d/1AbCdEfGhIjK/preview")
        self.assertIsNone(video_embed_url("http://youtu.be/dQw4w9WgXcQ"))
        self.assertIsNone(video_embed_url("https://evil.example/video"))
        self.assertIsNone(video_embed_url("javascript:alert(1)"))

    def test_resource_links_only_http(self):
        self.l3.resources = "Slides | https://example.com/s.pdf\nBad | javascript:alert(1)"
        self.assertEqual(self.l3.resource_list(), [{"title": "Slides", "url": "https://example.com/s.pdf"}])


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PublicSiteTests(AcademyTestCase):
    def test_course_detail_links_to_academy(self):
        r = self.client.get(reverse("course_detail", args=["ethical-hacking"]))
        self.assertContains(r, reverse("academy:course", args=["ethical-hacking"]))

    def test_header_shows_sign_in(self):
        self.assertContains(self.client.get(reverse("home")), reverse("academy:login"))

    def test_sitemap_lists_academy_course(self):
        self.assertContains(self.client.get("/sitemap.xml"), "/academy/course/ethical-hacking/")
