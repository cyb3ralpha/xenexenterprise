from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import Service


class SimplerDashboardTests(TestCase):
    def setUp(self):
        self.root = get_user_model().objects.create_superuser("root", "r@example.org", "Str0ng-pass-phrase!")
        self.client.force_login(self.root)

    def test_slug_and_order_filled_in_automatically(self):
        data = {"name": "Cloud Hosting", "description": "Fast hosting.", "status": "published"}
        self.client.post(reverse("control:add", args=["services"]), data)
        self.client.post(reverse("control:add", args=["services"]), data)
        self.assertEqual(sorted(Service.objects.values_list("slug", flat=True)), ["cloud-hosting", "cloud-hosting-2"])
        self.assertEqual(Service.objects.first().sort_order, 0)

    def test_technical_fields_in_advanced_box(self):
        r = self.client.get(reverse("control:add", args=["services"]))
        self.assertContains(r, "Advanced settings")
        self.assertContains(r, "Web address")

    def test_sidebar_is_short_and_grouped(self):
        r = self.client.get(reverse("control:overview"))
        groups = [g["name"] for g in r.context["nav"]]
        self.assertEqual(groups, ["Overview", "Inbox", "Website", "Academy", "Reports", "Settings"])
        labels = [i["label"] for g in r.context["nav"] for i in g["items"]]
        self.assertIn("Payments", labels)
        self.assertNotIn("All lessons", labels)
        self.assertNotIn("Visitor log", labels)
