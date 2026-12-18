"""Django settings for the Xenex Enterprise website.

All secrets and environment-specific values come from environment variables.
See .env.example for the full list. On Vercel the database is Neon (Postgres);
locally (no env vars set) it uses a SQLite file with DEBUG on.
"""
import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


ON_VERCEL = bool(os.environ.get("VERCEL"))

# --- Security ---
DEBUG = env_bool("DJANGO_DEBUG", default=not ON_VERCEL)

# Set MAINTENANCE_MODE=1 to show visitors the maintenance page (admins still see the site).
MAINTENANCE_MODE = env_bool("MAINTENANCE_MODE", default=False)

# --- Database URL ---
# DATABASE_URL, or the variables the Vercel Neon / Postgres integration sets
# automatically. The database must accept connections from the internet.
DATABASE_URL = next((os.environ[k] for k in (
    "DATABASE_URL", "POSTGRES_URL", "NEON_DATABASE_URL", "POSTGRES_PRISMA_URL")
    if os.environ.get(k)), "")
if ON_VERCEL and not DATABASE_URL:
    raise ImproperlyConfigured(
        "No database configured. In Vercel open Storage -> Create Database -> Neon (Postgres), "
        "connect it to this project, then redeploy.")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DATABASE_URL and not DEBUG:
        # Derived from the (secret) database URL so the site works without extra setup.
        # Setting DJANGO_SECRET_KEY explicitly is still recommended.
        import hashlib
        SECRET_KEY = hashlib.sha256(("xenex-secret:" + DATABASE_URL).encode()).hexdigest()
    elif not DEBUG:
        raise ImproperlyConfigured("Set the DJANGO_SECRET_KEY environment variable.")
    else:
        SECRET_KEY = "django-insecure-local-development-only"

ALLOWED_HOSTS = ["localhost", "127.0.0.1", ".vercel.app", "xenexenterprise.pk", "www.xenexenterprise.pk", "xenex.com", "www.xenex.com"] + env_list("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = ["https://*.vercel.app", "https://xenexenterprise.pk", "https://www.xenexenterprise.pk", "https://xenex.com", "https://www.xenex.com"] + env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
    SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SSL_REDIRECT", default=True)
X_FRAME_OPTIONS = "DENY"

# Set REQUIRE_2FA=1 to make every administrator turn on two-factor login before using the dashboard.
REQUIRE_2FA = env_bool("REQUIRE_2FA", default=False)

# Students sign in to the Academy here (the dashboard has its own login at /admin/login/).
LOGIN_URL = "/academy/login/"

# Dashboard sessions end after 8 hours, or when the browser closes.
SESSION_COOKIE_AGE = 60 * 60 * 8
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "core",
    "control",  # Xenex management dashboard at /admin/
    "academy",  # Xenex Academy student portal at /academy/
]

# Fresh migration history for the Xenex database (the old core/migrations and
# control/migrations folders belong to the previous project and are not used).
MIGRATION_MODULES = {"core": "core.xenex_migrations", "control": "control.xenex_migrations",
                     "academy": "academy.xenex_migrations"}

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.security.SecurityHeadersMiddleware",  # Content-Security-Policy, Permissions-Policy
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.middleware.MaintenanceModeMiddleware",  # MAINTENANCE_MODE environment variable
    "core.middleware.PageViewMiddleware",  # visitor analytics for the dashboard
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "xenex.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site",
            ],
        },
    },
]

WSGI_APPLICATION = "xenex.wsgi.application"

# --- Database ---
DATABASES = {
    "default": dj_database_url.parse(
        DATABASE_URL or f"sqlite:///{(BASE_DIR / 'db.sqlite3').as_posix()}",
        conn_max_age=0 if ON_VERCEL else 60,
        conn_health_checks=True,
    )
}
if DATABASES["default"]["ENGINE"] == "django.db.backends.postgresql" and "localhost" not in DATABASE_URL:
    # Neon only accepts encrypted connections.
    DATABASES["default"].setdefault("OPTIONS", {}).setdefault("sslmode", "require")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Karachi"
USE_I18N = True
USE_TZ = True

# --- Static & media files ---
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
# Serve straight from STATICFILES_DIRS too, so the site works whether or not
# collectstatic ran during the build.
WHITENOISE_USE_FINDERS = True

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    # Images bundled in media/ are read from disk; new uploads go to the database
    # on Vercel (read-only filesystem) and to media/ locally. See core/storage.py.
    "default": {"BACKEND": "core.storage.HybridMediaStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
DB_MEDIA_STORAGE = env_bool("DB_MEDIA_STORAGE", default=ON_VERCEL)

# Vercel rejects request bodies over 4.5 MB; keep uploads well under that.
DATA_UPLOAD_MAX_MEMORY_SIZE = 4 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 4 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}

# --- Email (optional) ---
# Alerts for new contact messages and applications are sent only when these are set
# in Vercel -> Settings -> Environment Variables. Never put the password in the code.
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", default=True)
EMAIL_TIMEOUT = 10
# The company mailbox: outgoing mail is sent as this address, replies from customers come back to it,
# and alerts about new inquiries, enrollments, orders and subscribers are delivered to it.
CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "hello@xenexenterprise.pk")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", f"Xenex Enterprise <{EMAIL_HOST_USER or CONTACT_EMAIL}>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
ALERT_EMAILS = env_list("ALERT_EMAILS") or [CONTACT_EMAIL]  # comma-separated addresses that receive alerts
if not EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"  # tests switch to locmem automatically
