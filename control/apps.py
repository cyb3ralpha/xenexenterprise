from django.apps import AppConfig


class ControlConfig(AppConfig):
    """Xenex management dashboard (served at /admin/)."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "control"
    verbose_name = "Xenex Dashboard"

    def ready(self):
        from django.db.models.signals import post_migrate
        from .roles import ensure_roles
        post_migrate.connect(ensure_roles, sender=self)
