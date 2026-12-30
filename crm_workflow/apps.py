from django.apps import AppConfig


class CrmWorkflowConfig(AppConfig):
    name = "crm_workflow"
    verbose_name = "CRM Workflow"

    def ready(self):
        # Import signals so Django registers them on startup
        import crm_workflow.signals  # noqa: F401
