from django.apps import AppConfig


class CrmConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "crm"
    verbose_name = "CRM"

    def ready(self):
        # The workflow is a services package rather than a separately installed app.
        # Importing here guarantees Deal conversion/stage signals are registered.
        from crm_workflow import signals  # noqa: F401
