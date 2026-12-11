"""Website settings page: edits show on the public site, and only allowed roles can change them."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from core.models import SiteSettings


def form_data(**changes):
    obj = SiteSettings.load()
    data = {f.name: getattr(obj, f.name) for f in SiteSettings._meta.fields
            if f.name not in ("id", "updated_at", "legal_updated", "maintenance_mode")}
    data = {k: ("" if v is None else v) for k, v in data.items()}
    data.update(changes)
    return {k: v for k, v in data.items() if v is not False}


class SiteSettingsTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.root = User.objects.create_superuser("root", "r@x.co", "pw-12345-long")
        self.viewer = User.objects.create_user("viewer", "v@x.co", "pw-12345-long", is_staff=True)
        self.viewer.groups.add(Group.objects.get(name="Viewer"))
        self.url = reverse("control:edit", args=["website-settings", 1])

    def test_defaults_match_the_shipped_site(self):
        html = self.client.get("/contact/").content.decode()
        self.assertIn("+92 335 6863761", html)
        self.assertIn("Monday - Friday", html)

    def test_saving_changes_the_public_site(self):
        self.client.force_login(self.root)
        r = self.client.post(self.url, form_data(phone="+92 300 0000000", instagram_url="https://instagram.com/xenex",
                                                 terms="<h2>New terms</h2>"))
        self.assertEqual(r.status_code, 302)
        html = self.client.get("/contact/").content.decode()
        self.assertIn("+92 300 0000000", html)
        self.assertIn("https://instagram.com/xenex", html)
        self.assertIn("New terms", self.client.get("/terms/").content.decode())
        self.assertIsNotNone(SiteSettings.load().legal_updated)

    def test_empty_social_links_are_hidden(self):
        html = self.client.get("/contact/").content.decode()
        self.assertNotIn('href="#"', html.split("socials", 1)[1][:400])

    def test_maintenance_switch(self):
        s = SiteSettings.load()
        s.maintenance_mode = True
        s.save()
        self.assertEqual(self.client.get("/").status_code, 503)
        self.client.force_login(self.root)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_payment_details_from_dashboard(self):
        s = SiteSettings.load()
        s.jazzcash_number = "03001112222"
        s.save()
        methods = s.payment_methods()
        self.assertEqual([m["key"] for m in methods], ["jazzcash"])

    def test_viewer_cannot_change(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.client.post(self.url, form_data(phone="+1 555"))
        self.assertNotEqual(SiteSettings.load().phone, "+1 555")

    def test_settings_cannot_be_deleted(self):
        self.client.force_login(self.root)
        self.assertNotEqual(self.client.get(reverse("control:delete", args=["website-settings", 1])).status_code, 200)
