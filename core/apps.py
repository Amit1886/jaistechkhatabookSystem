from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"
    verbose_name = "Enterprise Dynamic Core"

    def ready(self):
        # Register Phase 9 Page Registry and Architecture System Checks
        try:
            import core.page_checks  # noqa: F401
        except Exception:
            pass
