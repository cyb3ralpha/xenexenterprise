"""WSGI entry point for the Xenex Enterprise website (used by Vercel and gunicorn)."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "xenex.settings")
application = get_wsgi_application()
app = application  # Vercel's Python runtime looks for `app`

if os.environ.get("VERCEL") or os.environ.get("DJANGO_AUTO_SETUP") == "1":
    from core import bootstrap
    bootstrap.run()
