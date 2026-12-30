"""
whatsapp.hub — Multi-Provider WhatsApp Integration Hub

Provides:
  - A stable adapter ABC (base.py)
  - A provider registry with explicit allowlisting (registry.py)
  - Built-in adapters for Meta Cloud API and Web Gateway (adapters/)
  - Atomic provider switch service (switch_service.py)
  - Audit trail for provider switches (audit.py)

Usage:
    from whatsapp.hub.registry import get_adapter_class, list_registered_providers
    from whatsapp.hub.switch_service import activate_provider, deactivate_provider
    from whatsapp.hub.base import WhatsAppProviderAdapter, AdapterResult, ProviderCapability

Bootstrap (called from WhatsAppConfig.ready()):
    from whatsapp.hub.registry import bootstrap_hub
    bootstrap_hub()
"""
