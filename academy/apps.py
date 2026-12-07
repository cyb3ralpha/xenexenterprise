from django.apps import AppConfig


class AcademyConfig(AppConfig):
    """Xenex Academy: student accounts, purchased courses, lessons and certificates (/academy/)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "academy"
    verbose_name = "Xenex Academy"
