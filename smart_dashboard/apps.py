from django.apps import AppConfig


class SmartDashboardConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "smart_dashboard"
    verbose_name = "Smart Dashboard"

    def ready(self):
        from smart_dashboard import signals
