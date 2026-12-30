"""
whatsapp.hub.registry
=====================
Provider registry with explicit allowlisting.

SECURITY RULES:
  - Only classes listed in _ALLOWLISTED_ADAPTERS can be registered.
  - A platform administrator CANNOT add a new provider at runtime by supplying
    arbitrary Python — they must deploy reviewed adapter code and add its
    fully-qualified class name to this allowlist.
  - A provider manifest (JSON/YAML config) alone must NEVER cause code execution.
  - No dynamic import of arbitrary user/admin-supplied module paths.
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from whatsapp.hub.base import WhatsAppProviderAdapter

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Allowlist of trusted, reviewed, installed adapter class FQNs.
# Only classes listed here can be registered and instantiated.
# To add a new provider: implement the adapter, get it reviewed, then add it here.
# ---------------------------------------------------------------------------
_ALLOWLISTED_ADAPTERS: frozenset[str] = frozenset({
    "whatsapp.hub.adapters.meta_cloud_adapter.MetaCloudAdapter",
    "whatsapp.hub.adapters.web_gateway_adapter.WebGatewayAdapter",
    # OpenWA is an optional, development-only QR adapter.
    # It is allowlisted here but only registered when OPENWA_ENABLED=true.
    # To activate: set OPENWA_ENABLED=true in the environment and ensure
    # a platform administrator has reviewed and approved the deployment.
    "whatsapp.hub.adapters.openwa_adapter.OpenWAAdapter",
})

# Internal registry: provider_key → adapter class
_registry: dict[str, type[WhatsAppProviderAdapter]] = {}

_bootstrapped = False


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

def register_adapter(adapter_class: type[WhatsAppProviderAdapter]) -> None:
    """
    Register a provider adapter class.

    Raises ValueError if the class is not in the allowlist or lacks a provider_key.
    Logs a warning if an existing registration is overwritten (should not happen in prod).
    """
    fqn = f"{adapter_class.__module__}.{adapter_class.__qualname__}"
    if fqn not in _ALLOWLISTED_ADAPTERS:
        raise ValueError(
            f"Adapter '{fqn}' is not in the platform allowlist. "
            "Contact a platform engineer to add it after a security review. "
            f"Allowlisted: {sorted(_ALLOWLISTED_ADAPTERS)}"
        )
    key = (getattr(adapter_class, "provider_key", "") or "").strip()
    if not key:
        raise ValueError(
            f"Adapter class '{fqn}' must declare a non-empty 'provider_key' class attribute."
        )
    if key in _registry and _registry[key] is not adapter_class:
        logger.warning(
            "Provider adapter re-registered for key '%s': replacing %s with %s",
            key, _registry[key].__qualname__, adapter_class.__qualname__,
        )
    _registry[key] = adapter_class
    logger.debug("Registered WhatsApp provider adapter: key=%s class=%s", key, fqn)


# ---------------------------------------------------------------------------
# Lookup
# ---------------------------------------------------------------------------

def get_adapter_class(provider_key: str) -> type[WhatsAppProviderAdapter]:
    """
    Return the registered adapter class for a given provider_key.
    Raises KeyError if no adapter is registered for that key.
    """
    if provider_key not in _registry:
        raise KeyError(
            f"No registered adapter for provider key '{provider_key}'. "
            f"Registered keys: {sorted(_registry.keys())}"
        )
    return _registry[provider_key]


def get_adapter_class_or_none(provider_key: str) -> Optional[type[WhatsAppProviderAdapter]]:
    """Return the adapter class or None if not registered."""
    return _registry.get(provider_key)


def list_registered_providers() -> list[str]:
    """Return a sorted list of all registered provider keys."""
    return sorted(_registry.keys())


def is_provider_registered(provider_key: str) -> bool:
    """Return True if an adapter is registered for this provider key."""
    return provider_key in _registry


# ---------------------------------------------------------------------------
# Bootstrap (called once from WhatsAppConfig.ready())
# ---------------------------------------------------------------------------

def bootstrap_hub() -> None:
    """
    Import and register all built-in provider adapters.
    Safe to call multiple times — subsequent calls are no-ops.
    """
    global _bootstrapped
    if _bootstrapped:
        return

    errors = []

    try:
        from whatsapp.hub.adapters.meta_cloud_adapter import MetaCloudAdapter
        register_adapter(MetaCloudAdapter)
    except Exception as exc:
        errors.append(f"MetaCloudAdapter: {exc}")

    try:
        from whatsapp.hub.adapters.web_gateway_adapter import WebGatewayAdapter
        register_adapter(WebGatewayAdapter)
    except Exception as exc:
        errors.append(f"WebGatewayAdapter: {exc}")

    # OpenWA is an optional development adapter.
    # It is registered ONLY when OPENWA_ENABLED=true in the environment.
    # This prevents it from appearing as a selectable provider in production.
    try:
        from whatsapp.providers.openwa import is_openwa_enabled
        if is_openwa_enabled():
            from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
            register_adapter(OpenWAAdapter)
            logger.info(
                "WhatsApp Hub: OpenWA adapter registered (OPENWA_ENABLED=true). "
                "WARNING: OpenWA uses unofficial WhatsApp Web automation. "
                "Accounts may be restricted. Development use only."
            )
        else:
            logger.debug(
                "WhatsApp Hub: OpenWA adapter NOT registered (OPENWA_ENABLED is false/absent). "
                "Set OPENWA_ENABLED=true to enable for development."
            )
    except Exception as exc:
        errors.append(f"OpenWAAdapter: {exc}")

    if errors:
        logger.warning(
            "WhatsApp Hub bootstrap completed with errors: %s",
            "; ".join(errors),
        )
    else:
        logger.info(
            "WhatsApp Hub bootstrapped. Registered providers: %s",
            list_registered_providers(),
        )

    _bootstrapped = True
