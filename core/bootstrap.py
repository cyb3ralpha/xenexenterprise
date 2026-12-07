"""One-time automatic setup when the site boots on Vercel.

Runs migrations, loads the bundled site content into an empty database and
creates the first admin user from environment variables. Safe to run on every
cold start: each step is a no-op once done.
"""
import logging
import os

from django.core.management import call_command
from django.db import connection

log = logging.getLogger(__name__)
LOCK_ID = 7210432  # arbitrary constant for the Postgres advisory lock


def _lock(acquire):
    if connection.vendor == "postgresql":
        with connection.cursor() as cur:
            cur.execute("SELECT pg_advisory_lock(%s)" if acquire else "SELECT pg_advisory_unlock(%s)", [LOCK_ID])
    elif connection.vendor == "mysql":
        with connection.cursor() as cur:
            if acquire:
                cur.execute("SELECT GET_LOCK('xenex_bootstrap', 60)")
            else:
                cur.execute("SELECT RELEASE_LOCK('xenex_bootstrap')")


def run():
    try:
        _lock(True)
        try:
            call_command("migrate", interactive=False, verbosity=0)

            from core.models import BlogPost, Course, Service
            if not (Service.objects.exists() or Course.objects.exists() or BlogPost.objects.exists()):
                call_command("loaddata", "xenex_content", verbosity=0)
                log.warning("Xenex: loaded starter content (services, courses, blog).")

            from django.contrib.auth import get_user_model
            User = get_user_model()
            username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "").strip()
            password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "")
            if username and password and not User.objects.filter(is_superuser=True).exists():
                User.objects.create_superuser(username, os.environ.get("DJANGO_SUPERUSER_EMAIL", ""), password)
                log.warning("Xenex: created admin user %s.", username)

            # Owner-approved password reset: set ADMIN_RESET_PASSWORD (10+ characters) in Vercel,
            # redeploy, log in, then delete the variable. Only the owner can set Vercel variables.
            new_pw = os.environ.get("ADMIN_RESET_PASSWORD", "")
            reset_user = os.environ.get("ADMIN_RESET_USERNAME", "").strip() or username
            if new_pw and reset_user and len(new_pw) >= 10:
                u = User.objects.filter(username=reset_user, is_staff=True).first()
                if u is not None and not u.check_password(new_pw):
                    u.set_password(new_pw)
                    u.save(update_fields=["password"])
                    log.warning("Xenex: password reset for %s from ADMIN_RESET_PASSWORD.", reset_user)
        finally:
            _lock(False)
    except Exception:
        log.exception("Xenex: automatic setup failed")
    finally:
        connection.close()
