"""Tests for two-factor login, revision history, scheduled blog posts, the media library,
overview charts, email alerts and the admin password reset."""
from datetime import timedelta

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import BlogPost, ContactMessage, MediaAsset, Service, StoredFile

from . import twofactor
from .models import AuditLog, ContentRevision, TwoFactor
from .roles import ensure_roles
from .tests import PASSWORD, make_user

GIF = (b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,"
       b"\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;")
def png_bytes():
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (4, 3), (138, 43, 226)).save(buf, "PNG")
    return buf.getvalue()


PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def now_code(secret):
    return twofactor._code(secret, twofactor.current_step())


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.root = make_user("root", superuser=True)
        cls.media = make_user("media1", "Administrator")
        cls.viewer = make_user("viewer1", "Viewer")
        cls.editor = make_user("editor1", "Editor")


class TwoFactorTests(Base):
    def _enable(self, user):
        secret = twofactor.new_secret()
        codes, hashes = twofactor.new_recovery_codes()
        TwoFactor.objects.create(user=user, secret=secret, enabled=True, recovery_codes=hashes)
        return secret, codes

    def _password_step(self, username="root"):
        return self.client.post(reverse("control:login"), {"username": username, "password": PASSWORD})

    def test_setup_flow(self):
        self.client.force_login(self.root)
        r = self.client.get(reverse("control:two_factor"))
        self.assertContains(r, "Set up in 3 steps")
        self.assertContains(r, "<svg")  # QR code
        secret = self.client.session["xv_2fa_setup"]
        r = self.client.post(reverse("control:two_factor"), {"action": "enable", "code": "000000"}, follow=True)
        self.assertFalse(TwoFactor.objects.filter(user=self.root, enabled=True).exists())
        r = self.client.post(reverse("control:two_factor"), {"action": "enable", "code": now_code(secret)}, follow=True)
        self.assertTrue(TwoFactor.objects.filter(user=self.root, enabled=True).exists())
        self.assertContains(r, "Your recovery codes")

    def test_login_requires_code(self):
        secret, _ = self._enable(self.root)
        r = self._password_step()
        self.assertRedirects(r, reverse("control:login_2fa"))
        self.assertNotIn("_auth_user_id", self.client.session)  # not logged in yet
        self.assertEqual(self.client.get(reverse("control:overview")).status_code, 302)
        r = self.client.post(reverse("control:login_2fa"), {"code": now_code(secret)})
        self.assertRedirects(r, reverse("control:overview"))
        self.assertEqual(self.client.get(reverse("control:overview")).status_code, 200)

    def test_code_cannot_be_reused(self):
        secret, _ = self._enable(self.root)
        code = now_code(secret)
        self._password_step()
        self.client.post(reverse("control:login_2fa"), {"code": code})
        self.client.logout()
        self._password_step()
        r = self.client.post(reverse("control:login_2fa"), {"code": code}, follow=True)
        self.assertContains(r, "didn")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_recovery_code_works_once(self):
        _, codes = self._enable(self.root)
        self._password_step()
        self.client.post(reverse("control:login_2fa"), {"code": codes[0]})
        self.assertIn("_auth_user_id", self.client.session)
        self.client.logout()
        self._password_step()
        self.client.post(reverse("control:login_2fa"), {"code": codes[0]})
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_wrong_codes_lock_out(self):
        secret, _ = self._enable(self.root)
        self._password_step()
        for _ in range(5):
            self.client.post(reverse("control:login_2fa"), {"code": "111111"})
        r = self.client.post(reverse("control:login_2fa"), {"code": now_code(secret)}, follow=True)
        self.assertContains(r, "Too many failed attempts")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_verify_page_without_password_step_redirects(self):
        r = self.client.get(reverse("control:login_2fa"))
        self.assertRedirects(r, reverse("control:login"))

    def test_disable_needs_password_and_code(self):
        secret, _ = self._enable(self.root)
        self.client.force_login(self.root)
        self.client.post(reverse("control:two_factor"), {"action": "disable", "password": "wrong", "code": now_code(secret)})
        self.assertTrue(TwoFactor.objects.filter(user=self.root).exists())
        self.client.post(reverse("control:two_factor"), {"action": "disable", "password": PASSWORD, "code": now_code(secret)})
        self.assertFalse(TwoFactor.objects.filter(user=self.root).exists())

    def test_superuser_can_reset_and_others_cannot(self):
        self._enable(self.editor)
        self.client.force_login(self.media)
        self.client.post(reverse("control:admin_reset_2fa", args=[self.editor.pk]))
        self.assertTrue(TwoFactor.objects.filter(user=self.editor).exists())
        self.client.force_login(self.root)
        self.client.post(reverse("control:admin_reset_2fa", args=[self.editor.pk]))
        self.assertFalse(TwoFactor.objects.filter(user=self.editor).exists())

    @override_settings(REQUIRE_2FA=True)
    def test_require_2fa_redirects_to_setup(self):
        self.client.force_login(self.editor)
        r = self.client.get(reverse("control:overview"))
        self.assertRedirects(r, reverse("control:two_factor"))
        self.assertEqual(self.client.get(reverse("control:two_factor")).status_code, 200)


class RevisionTests(Base):
    def _post(self, obj, name):
        return self.client.post(reverse("control:edit", args=["services", obj.pk]),
                                {"name": name, "slug": obj.slug, "description": "d", "status": "published", "sort_order": 0})

    def test_edit_keeps_history_and_restore_works(self):
        p = Service.objects.create(name="Original Name", slug="orig", description="d", status="published")
        self.client.force_login(self.root)
        url = reverse("control:edit", args=["services", p.pk])
        self._post(p, "Second Name")
        self._post(p, "Third Name")
        revs = ContentRevision.objects.filter(object_id=str(p.pk)).order_by("created_at", "id")
        self.assertEqual(revs.count(), 3)  # baseline + 2 edits
        self.assertEqual(revs[0].data["fields"]["name"], "Original Name")
        page = self.client.get(url)
        self.assertContains(page, "History")
        r = self.client.post(reverse("control:restore", args=["services", p.pk, revs[0].pk]), follow=True)
        p.refresh_from_db()
        self.assertEqual(p.name, "Original Name")
        self.assertContains(r, "Restored the version")
        self.assertTrue(AuditLog.objects.filter(action="restore", object_id=str(p.pk)).exists())

    def test_revision_of_other_record_is_rejected(self):
        a = Service.objects.create(name="A", slug="a", description="d")
        b = Service.objects.create(name="B", slug="b", description="d")
        self.client.force_login(self.root)
        self._post(a, "A2")
        rev = ContentRevision.objects.filter(object_id=str(a.pk)).first()
        r = self.client.post(reverse("control:restore", args=["services", b.pk, rev.pk]))
        self.assertEqual(r.status_code, 404)
        b.refresh_from_db()
        self.assertEqual(b.name, "B")

    def test_viewer_cannot_restore(self):
        p = Service.objects.create(name="Keep", slug="keep", description="d")
        self.client.force_login(self.root)
        self._post(p, "Changed")
        rev = ContentRevision.objects.filter(object_id=str(p.pk)).order_by("created_at", "id").first()
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(reverse("control:restore", args=["services", p.pk, rev.pk])).status_code, 403)


class SchedulingTests(Base):
    def test_future_dated_blog_post_is_hidden(self):
        post = BlogPost.objects.create(title="Future Post", slug="future-post", body="<p>Soon</p>", status="published",
                                       published_at=timezone.now() + timedelta(days=2))
        self.assertNotContains(self.client.get(reverse("blog")), "Future Post")
        self.assertRedirects(self.client.get(post.get_url()), reverse("blog"), fetch_redirect_response=False)
        self.assertNotIn("future-post", self.client.get("/sitemap.xml").content.decode())
        self.client.force_login(self.root)
        self.assertContains(self.client.get(reverse("control:list", args=["blog"])), "Scheduled")
        self.assertEqual(self.client.get(post.get_url() + "?preview=1").status_code, 200)

    def test_past_dated_post_is_live(self):
        BlogPost.objects.create(title="Live Now", slug="live-now", body="<p>Now</p>", status="published",
                                published_at=timezone.now() - timedelta(minutes=1))
        self.assertContains(self.client.get(reverse("blog")), "Live Now")


@override_settings(DB_MEDIA_STORAGE=True)
class MediaLibraryTests(Base):
    def _upload(self, data=GIF, name="pic.gif"):
        return self.client.post(reverse("control:media_upload"),
                                {"files": [SimpleUploadedFile(name, data, content_type="image/gif")], "category": "blog"},
                                follow=True)

    def test_upload_list_and_delete_unused(self):
        self.client.force_login(self.media)
        r = self._upload()
        self.assertContains(r, "Uploaded 1 file")
        asset = MediaAsset.objects.get()
        self.assertEqual((asset.width, asset.height, asset.category), (1, 1, "blog"))
        self.assertTrue(StoredFile.objects.filter(name=asset.file.name).exists())
        self.assertContains(self.client.get(reverse("control:media")), asset.file.name.rsplit("/", 1)[-1][:6])
        self.client.post(reverse("control:media_delete"), {"name": asset.file.name})
        self.assertFalse(StoredFile.objects.filter(name=asset.file.name).exists())

    def test_used_file_cannot_be_deleted(self):
        self.client.force_login(self.root)
        self._upload()
        asset = MediaAsset.objects.get()
        BlogPost.objects.create(title="Uses It", slug="uses-it", body="x", featured_image=asset.file.name)
        r = self.client.post(reverse("control:media_delete"), {"name": asset.file.name}, follow=True)
        self.assertContains(r, "can&#x27;t be deleted")
        self.assertTrue(StoredFile.objects.filter(name=asset.file.name).exists())

    def test_non_image_rejected(self):
        self.client.force_login(self.root)
        r = self._upload(b"<?php echo 1; ?>", "evil.gif")
        self.assertContains(r, "isn&#x27;t a valid image")
        self.assertFalse(MediaAsset.objects.exists())

    def test_permissions(self):
        self.client.force_login(make_user("support1", "Sales & Support"))  # no media access
        self.assertEqual(self.client.get(reverse("control:media")).status_code, 403)
        self.client.force_login(self.viewer)  # read-only
        self.assertEqual(self.client.get(reverse("control:media")).status_code, 200)
        self.assertEqual(self._upload().status_code, 403)
        self.client.force_login(self.editor)  # can view and upload, not delete
        self.assertEqual(self.client.get(reverse("control:media")).status_code, 200)
        self._upload()
        asset = MediaAsset.objects.get()
        self.assertEqual(self.client.post(reverse("control:media_delete"), {"name": asset.file.name}).status_code, 403)

    def test_private_files_never_listed(self):
        StoredFile.objects.create(name="private/docs/secret.pdf", content=PDF, size=len(PDF))
        self.client.force_login(self.root)
        self.assertNotContains(self.client.get(reverse("control:media")), "secret.pdf")
        r = self.client.post(reverse("control:media_delete"), {"name": "private/docs/secret.pdf"})
        self.assertTrue(StoredFile.objects.filter(name="private/docs/secret.pdf").exists())


class ChartsAndEmailTests(Base):
    def test_overview_lists_new_submissions(self):
        ContactMessage.objects.create(name="Amina", email="a@example.org", subject="Hello", message="M")
        self.client.force_login(self.root)
        r = self.client.get(reverse("control:overview"))
        self.assertContains(r, "Amina: Hello")
        self.assertEqual([t for t in r.context["todo"] if t["label"] == "New messages"][0]["value"], 1)
        # charts moved to the Visitors & trends page
        self.assertEqual(self.client.get(reverse("control:analytics")).status_code, 200)

    def test_no_email_without_settings(self):
        self.client.post(reverse("contact"), {"name": "N", "email": "n@example.org", "subject": "Other", "message": "Hello there"})
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(EMAIL_HOST="smtp.example.org", ALERT_EMAILS=["team@example.org"],
                       EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_alert_email_sent_for_new_message(self):
        self.client.post(reverse("contact"), {"name": "N", "email": "n@example.org", "subject": "Partnership",
                                              "message": "Hello there"})
        self.assertEqual(len(mail.outbox), 2)  # alert to the team + confirmation to the visitor
        self.assertIn("Partnership", mail.outbox[0].subject)
        self.assertTrue(mail.outbox[0].subject.startswith("[Xenex]"))
        self.assertEqual(mail.outbox[0].to, ["team@example.org"])
        self.assertEqual(mail.outbox[0].reply_to, ["n@example.org"])
        self.assertEqual(mail.outbox[1].to, ["n@example.org"])

    @override_settings(EMAIL_HOST="smtp.invalid", ALERT_EMAILS=["team@example.org"],
                       EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend", EMAIL_PORT=1, EMAIL_TIMEOUT=1)
    def test_failed_email_is_logged_and_message_still_saved(self):
        self.client.post(reverse("contact"), {"name": "F", "email": "f@example.org", "subject": "Other", "message": "Message text"})
        self.assertTrue(ContactMessage.objects.filter(name="F").exists())
        self.assertTrue(AuditLog.objects.filter(action="email", success=False).exists())
        self.client.force_login(self.root)
        self.assertContains(self.client.get(reverse("control:overview")), "alert email")


class PasswordResetBootstrapTests(TestCase):
    def _run(self, env):
        import os
        from unittest import mock
        from core import bootstrap
        with mock.patch.dict(os.environ, env), mock.patch.object(bootstrap, "call_command"), \
                mock.patch.object(bootstrap.connection, "close"):
            bootstrap.run()

    def test_reset_sets_new_password_for_staff_account(self):
        from django.contrib.auth import get_user_model
        u = get_user_model().objects.create_user("xenex", password="old-password-123", is_staff=True)
        self._run({"DJANGO_SUPERUSER_USERNAME": "xenex", "ADMIN_RESET_PASSWORD": "Brand-new-pass-1"})
        u.refresh_from_db()
        self.assertTrue(u.check_password("Brand-new-pass-1"))

    def test_short_password_or_non_staff_ignored(self):
        from django.contrib.auth import get_user_model
        u = get_user_model().objects.create_user("xenex", password="old-password-123", is_staff=True)
        self._run({"DJANGO_SUPERUSER_USERNAME": "xenex", "ADMIN_RESET_PASSWORD": "short"})
        v = get_user_model().objects.create_user("visitor", password="old-password-123", is_staff=False)
        self._run({"ADMIN_RESET_USERNAME": "visitor", "ADMIN_RESET_PASSWORD": "Brand-new-pass-1"})
        u.refresh_from_db(); v.refresh_from_db()
        self.assertTrue(u.check_password("old-password-123"))
        self.assertTrue(v.check_password("old-password-123"))
