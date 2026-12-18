"""Tests for the public Xenex website: pages, forms, publishing rules, old PHP links and security."""
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import (Announcement, BlogPost, ContactMessage, Course, Enrollment, Newsletter, Service,
                         ServiceInquiry, Subscriber)

from .roles import ensure_roles
from .tests import make_user


class SiteBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("loaddata", "xenex_content", verbosity=0)
        cls.service = Service.objects.get(slug="web-development")
        cls.course = Course.objects.get(slug="python-programming")


class PageTests(SiteBase):
    def test_every_public_page_renders(self):
        post = BlogPost.public().first()
        issue = Newsletter.objects.create(subject="December Update", slug="december-update", content="<p>News</p>",
                                          status="published", sent_at=timezone.now() - timedelta(days=1))
        urls = [reverse(n) for n in ("home", "about", "services", "courses", "blog", "newsletter", "contact",
                                     "inquiry", "enroll", "privacy", "terms")]
        urls += [self.service.get_url(), self.course.get_url(), post.get_url(), issue.get_url(),
                 reverse("inquiry_service", args=[self.service.slug]), reverse("enroll_course", args=[self.course.slug])]
        for url in urls:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertNotContains(r, "XEVION", msg_prefix=url)
            self.assertNotContains(r, "xevion", msg_prefix=url)

    def test_branding_and_logo(self):
        r = self.client.get(reverse("home"))
        self.assertContains(r, "/static/logo/xenex-logo-sm.png")
        self.assertContains(r, "/static/css/theme.css")
        self.assertContains(r, "/static/icons/favicon.ico")
        self.assertContains(r, "Your Vision, Our Technology")
        self.assertContains(r, "Software, AI &amp; Cyber Security Company in Pakistan</title>")

    def test_homepage_shows_featured_services_only(self):
        r = self.client.get(reverse("home"))
        self.assertContains(r, "Web Development")
        self.assertNotContains(r, "Mobile apps for Android and iOS")  # App Development is not featured

    def test_homepage_fallback_when_no_services(self):
        Service.objects.all().delete()
        r = self.client.get(reverse("home"))
        self.assertContains(r, "Digital Transformation")

    def test_services_menu_lists_published_services(self):
        self.service.status = "draft"
        self.service.save()
        r = self.client.get(reverse("about"))
        self.assertNotContains(r, self.service.get_url())
        self.assertContains(r, Service.objects.get(slug="cybersecurity").get_url())

    def test_service_detail_shows_features_and_technologies(self):
        r = self.client.get(self.service.get_url())
        self.assertContains(r, "Key Features")
        self.assertContains(r, "Responsive design for every screen size")
        self.assertContains(r, "Technologies We Use")
        self.assertContains(r, reverse("inquiry_service", args=[self.service.slug]))

    def test_course_prices_formatted(self):
        r = self.client.get(self.course.get_url())
        self.assertContains(r, "Rs. 22,000")
        self.assertContains(r, "Rs. 7,000")
        self.assertContains(r, "Data Structures")

    def test_404_page(self):
        r = self.client.get("/no-such-page/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "Page Not Found", status_code=404)


class PublishingTests(SiteBase):
    def test_draft_service_hidden_and_previewable_by_staff(self):
        s = Service.objects.create(name="Secret Service", slug="secret", description="d", status="draft")
        self.assertNotContains(self.client.get(reverse("services")), "Secret Service")
        self.assertRedirects(self.client.get(s.get_url()), reverse("services"), fetch_redirect_response=False)
        self.assertRedirects(self.client.get(s.get_url() + "?preview=1"), reverse("services"), fetch_redirect_response=False)
        ensure_roles()
        self.client.force_login(make_user("ed", "Editor"))
        r = self.client.get(s.get_url() + "?preview=1")
        self.assertContains(r, "Preview: this page is not published")

    def test_closed_course_visible_but_not_enrollable(self):
        self.course.status = "closed"
        self.course.save()
        r = self.client.get(self.course.get_url())
        self.assertContains(r, "Enrollment for this course is currently closed")
        self.assertRedirects(self.client.get(reverse("enroll_course", args=[self.course.slug])), reverse("courses"),
                             fetch_redirect_response=False)

    def test_draft_course_hidden(self):
        self.course.status = "draft"
        self.course.save()
        self.assertNotContains(self.client.get(reverse("courses")), "Python Programming")

    def test_unpublished_newsletter_hidden(self):
        Newsletter.objects.create(subject="Draft Issue", slug="draft-issue", content="x", status="draft")
        self.assertNotContains(self.client.get(reverse("newsletter")), "Draft Issue")

    def test_blog_pagination(self):
        for i in range(8):
            BlogPost.objects.create(title=f"Post {i}", slug=f"post-{i}", body="<p>x</p>", status="published",
                                    published_at=timezone.now() - timedelta(hours=i + 1))
        r = self.client.get(reverse("blog"))
        self.assertContains(r, 'aria-current="page">1<')
        self.assertEqual(self.client.get(reverse("blog") + "?page=2").status_code, 200)

    def test_announcement_banner_schedule_and_safe_link(self):
        Announcement.objects.create(message="New batch starts soon", link_url="javascript:alert(1)", status="published")
        r = self.client.get(reverse("home"))
        self.assertContains(r, "New batch starts soon")
        self.assertNotContains(r, "javascript:alert")
        Announcement.objects.update(starts_at=timezone.now() + timedelta(days=1))
        self.assertNotContains(self.client.get(reverse("home")), "New batch starts soon")

    def test_sitemap_and_robots(self):
        xml = self.client.get("/sitemap.xml").content.decode()
        self.assertIn(self.service.get_url(), xml)
        self.assertIn(self.course.get_url(), xml)
        self.assertNotIn("/admin/", xml)
        self.assertIn("Disallow: /admin/", self.client.get("/robots.txt").content.decode())


class FormTests(SiteBase):
    def test_contact_form_saves_message(self):
        r = self.client.post(reverse("contact"), {"name": "Ayesha", "email": "a@example.org", "phone": "+92 300 1234567",
                                                  "subject": "General Inquiry", "message": "I have a question about you."},
                             follow=True)
        self.assertContains(r, "Thank you for your message!")
        m = ContactMessage.objects.get()
        self.assertEqual((m.name, m.subject, m.status), ("Ayesha", "General Inquiry", "new"))

    def test_contact_form_validation(self):
        r = self.client.post(reverse("contact"), {"name": "", "email": "not-an-email", "message": "short"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Message must be at least 10 characters long.")
        self.assertFalse(ContactMessage.objects.exists())

    def test_contact_prefill_for_course(self):
        r = self.client.get(reverse("contact") + f"?enroll={self.course.slug}")
        self.assertContains(r, "I would like to enroll in the Python Programming course.")
        self.assertContains(r, "Enrolling In:")

    def test_service_inquiry(self):
        url = reverse("inquiry_service", args=[self.service.slug])
        r = self.client.get(url)
        self.assertContains(r, "You are inquiring about:")
        r = self.client.post(url, {"service": self.service.pk, "name": "Bilal", "email": "b@example.org",
                                   "phone": "", "message": "We need a new company website."}, follow=True)
        self.assertContains(r, "Thank you for your inquiry about Web Development!")
        inq = ServiceInquiry.objects.get()
        self.assertEqual((inq.service, inq.service_name), (self.service, "Web Development"))

    def test_service_inquiry_rejects_draft_service(self):
        self.service.status = "draft"
        self.service.save()
        self.client.post(reverse("inquiry"), {"service": self.service.pk, "name": "B", "email": "b@example.org",
                                              "message": "We need a new company website."})
        self.assertFalse(ServiceInquiry.objects.exists())

    def test_enrollment(self):
        url = reverse("enroll_course", args=[self.course.slug])
        r = self.client.post(url, {"course": self.course.pk, "full_name": "Sara Khan", "father_name": "",
                                   "email": "sara@example.org", "phone": "0300 1234567", "whatsapp": "",
                                   "city": "Haripur", "education": "BS", "experience": "beginner",
                                   "learning_mode": "online", "reason": "I want to learn Python.", "message": ""},
                             follow=True)
        self.assertContains(r, "Enrollment Submitted Successfully!")
        e = Enrollment.objects.get()
        self.assertContains(r, e.reference)
        self.assertEqual((e.course_name, e.status), ("Python Programming", "pending"))
        # refreshing the page doesn't show the confirmation again
        self.assertNotContains(self.client.get(url + "?done=1"), "Enrollment Submitted Successfully!")

    def test_enrollment_validation(self):
        r = self.client.post(reverse("enroll"), {"course": "", "full_name": "", "email": "bad", "phone": "abc",
                                                 "learning_mode": "online", "reason": ""})
        self.assertContains(r, "Please select a course.")
        self.assertContains(r, "Please enter a valid phone number.")
        self.assertContains(r, "Please tell us why you want to join this course.")
        self.assertFalse(Enrollment.objects.exists())

    def test_cannot_enroll_in_closed_course(self):
        self.course.status = "closed"
        self.course.save()
        self.client.post(reverse("enroll"), {"course": self.course.pk, "full_name": "X", "email": "x@example.org",
                                             "phone": "0300 1234567", "learning_mode": "online", "reason": "r"})
        self.assertFalse(Enrollment.objects.exists())

    def test_newsletter_subscribe_and_reactivate(self):
        r = self.client.post(reverse("newsletter"), {"email": "Reader@Example.org"}, follow=True)
        self.assertContains(r, "Thank you for subscribing")
        self.assertEqual(Subscriber.objects.get().email, "reader@example.org")
        Subscriber.objects.update(status="unsubscribed")
        r = self.client.post(reverse("newsletter"), {"email": "reader@example.org"}, follow=True)
        self.assertContains(r, "Your subscription has been reactivated")
        self.assertEqual(Subscriber.objects.get().status, "active")

    def test_honeypot_blocks_bots(self):
        self.client.post(reverse("contact"), {"name": "Bot", "email": "bot@example.org", "message": "Buy now buy now",
                                              "company_website": "http://spam.example"})
        self.assertFalse(ContactMessage.objects.exists())

    def test_rate_limit(self):
        data = {"name": "N", "email": "n@example.org", "message": "Hello there, team!"}
        for _ in range(5):
            self.client.post(reverse("contact"), data)
        r = self.client.post(reverse("contact"), data)
        self.assertContains(r, "several requests in a short time")
        self.assertEqual(ContactMessage.objects.count(), 5)


class LegacyLinkTests(SiteBase):
    def test_old_php_urls_redirect(self):
        cases = {
            "/index.php": "/", "/about.php": "/about/", "/services.php": "/services/",
            "/service-detail.php?slug=web-development": "/services/web-development/",
            "/course-detail.php?slug=python-programming": "/courses/python-programming/",
            "/enroll.php?course=python-programming": "/enroll/python-programming/",
            "/service-inquiry.php?service=web-development": "/inquiry/web-development/",
            "/blog-detail.php?slug=welcome-to-the-xenex-blog": "/blog/welcome-to-the-xenex-blog/",
            "/contact.php": "/contact/",
        }
        for old, new in cases.items():
            r = self.client.get(old)
            self.assertEqual(r.status_code, 301, old)
            self.assertEqual(r["Location"], new, old)
        issue = Newsletter.objects.create(subject="Old", slug="old-issue", content="x", status="published")
        self.assertEqual(self.client.get(f"/newsletter-detail.php?id={issue.pk}")["Location"], issue.get_url())
        self.assertEqual(self.client.get("/unknown.php").status_code, 404)


class SecurityTests(SiteBase):
    def test_security_headers(self):
        r = self.client.get(reverse("home"))
        csp = r["Content-Security-Policy"]
        self.assertIn("default-src 'self'", csp)
        self.assertIn("frame-src https://www.google.com", csp)
        self.assertEqual(r["X-Frame-Options"], "DENY")

    def test_user_input_is_escaped(self):
        ContactMessage.objects.create(name="<script>x</script>", email="a@example.org", message="m")
        ensure_roles()
        self.client.force_login(make_user("root", superuser=True))
        r = self.client.get(reverse("control:list", args=["inquiries"]))
        self.assertNotContains(r, "<script>x</script>")

    def test_private_media_never_served(self):
        self.assertEqual(self.client.get("/media/private/anything.pdf").status_code, 404)
        self.assertEqual(self.client.get("/media/../xenex/settings.py").status_code, 404)
