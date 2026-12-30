from django.apps import AppConfig
from django.conf import settings


class WhatsAppConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "whatsapp"
    verbose_name = "WhatsApp Automation"

    def ready(self) -> None:
        if not getattr(settings, "LIGHTWEIGHT_DEPLOYMENT", False):
            try:
                from whatsapp import signals  # noqa: F401
            except Exception:
                # Avoid breaking app startup if optional deps are missing during migrations/tests.
                pass

        # Bootstrap the Multi-Provider Hub registry.
        # Registers MetaCloudAdapter and WebGatewayAdapter with the allowlisted registry.
        try:
            from whatsapp.hub.registry import bootstrap_hub
            bootstrap_hub()
        except Exception:
            # Never block Django startup.
            pass

        if getattr(settings, "LIGHTWEIGHT_DEPLOYMENT", False):
            return

        # Dev/desktop quality-of-life: auto-start the bundled Node gateway when running Django runserver.
        try:
            from whatsapp.services.gateway_autostart import ensure_gateway_running

            ensure_gateway_running()
        except Exception:
            # Never block Django startup.
            return
