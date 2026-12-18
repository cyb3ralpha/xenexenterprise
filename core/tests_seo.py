"""Technical SEO: canonical links, structured data, sitemap, robots and llms.txt."""
import json
import os
import re
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse


def ld_blocks(html):
    return [json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]


class SeoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("loaddata", "xenex_content", verbosity=0)

    def test_home_meta_and_structured_data(self):
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn('<link rel="canonical" href="http://testserver/">', html)
        self.assertIn('property="og:url"', html)
        self.assertIn('name="robots" content="index, follow', html)
        types = [b.get("@type") for b in ld_blocks(html)]
        self.assertIn("FAQPage", types)
        graph = ld_blocks(html)[0]["@graph"]
        self.assertIn("Organization", graph[0]["@type"])
        self.assertEqual(graph[1]["@type"], "WebSite")
        self.assertIn('class="faq__item', html)
        self.assertIn("Company in Pakistan</span>", html)  # keyword line inside the H1

    def test_service_page_has_service_and_breadcrumb_schema(self):
        html = self.client.get("/services/web-development/").content.decode()
        types = [b.get("@type") for b in ld_blocks(html)]
        self.assertIn("Service", types)
        self.assertIn("BreadcrumbList", types)
        self.assertIn('aria-label="Breadcrumb"', html)
        self.assertIn("Web Development Services in Pakistan | Xenex Enterprise</title>", html)

    def test_sitemap_has_lastmod_and_no_duplicates(self):
        xml = self.client.get("/sitemap.xml").content.decode()
        self.assertIn("<lastmod>", xml)
        locs = re.findall(r"<loc>(.*?)</loc>", xml)
        self.assertEqual(len(locs), len(set(locs)))

    def test_site_url_controls_canonical_and_previews_are_blocked(self):
        with mock.patch.dict(os.environ, {"SITE_URL": "https://www.xenex.com"}):
            html = self.client.get(reverse("about")).content.decode()
            self.assertIn('<link rel="canonical" href="https://www.xenex.com/about/">', html)
            robots = self.client.get("/robots.txt").content.decode()
            self.assertIn("Disallow: /\n", robots)  # testserver is not the main host
            robots_main = self.client.get("/robots.txt", HTTP_HOST="www.xenex.com").content.decode()
            self.assertIn("Sitemap: https://www.xenex.com/sitemap.xml", robots_main)

    def test_llms_txt(self):
        r = self.client.get("/llms.txt")
        self.assertEqual(r.status_code, 200)
        self.assertIn("## Services", r.content.decode())

    def test_404_is_noindex(self):
        r = self.client.get("/no-such-page/")
        self.assertContains(r, 'name="robots" content="noindex, follow"', status_code=404)


class EmailTests(TestCase):
    """Mail goes out as hello@xenexenterprise.pk; replies reach the right person."""

    @classmethod
    def setUpTestData(cls):
        call_command("loaddata", "xenex_content", verbosity=0)

    def _mail(self):
        from django.test import override_settings
        return override_settings(EMAIL_HOST="smtp.zoho.com", ALERT_EMAILS=["hello@xenexenterprise.pk"],
                                 DEFAULT_FROM_EMAIL="Xenex Enterprise <hello@xenexenterprise.pk>",
                                 CONTACT_EMAIL="hello@xenexenterprise.pk")

    def test_subscribe_sends_alert_and_welcome(self):
        from django.core import mail
        with self._mail():
            self.client.post(reverse("newsletter"), {"email": "reader@example.com"})
        self.assertEqual(len(mail.outbox), 2)
        alert, welcome = mail.outbox
        self.assertEqual(alert.to, ["hello@xenexenterprise.pk"])
        self.assertEqual(alert.reply_to, ["reader@example.com"])
        self.assertEqual(welcome.to, ["reader@example.com"])
        self.assertEqual(welcome.reply_to, ["hello@xenexenterprise.pk"])
        self.assertIn("hello@xenexenterprise.pk", welcome.from_email)

    def test_contact_alert_reply_goes_to_visitor(self):
        from django.core import mail
        with self._mail():
            self.client.post(reverse("contact"), {"name": "Ali", "email": "ali@example.com", "phone": "",
                                                  "subject": "Partnership", "message": "Hello there team"})
        to_team = [m for m in mail.outbox if m.to == ["hello@xenexenterprise.pk"]]
        self.assertEqual(len(to_team), 1)
        self.assertEqual(to_team[0].reply_to, ["ali@example.com"])

    def test_no_mail_without_provider(self):
        from django.core import mail
        self.client.post(reverse("newsletter"), {"email": "quiet@example.com"})
        self.assertEqual(len(mail.outbox), 0)

    def test_site_shows_company_email(self):
        self.assertContains(self.client.get(reverse("contact")), "hello@xenexenterprise.pk")
