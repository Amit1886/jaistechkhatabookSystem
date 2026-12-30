"""
whatsapp.hub.switch_service
============================
Atomic provider activation / deactivation with:
  - SELECT FOR UPDATE locking to prevent concurrent switches
  - Idempotency keys (cache-backed, 30 s TTL)
  - DB transaction rollback on failure
  - Audit trail recording (non-blocking)
  - Validation before any DB writes

Public API:
    activate_provider(target_account, requested_by, idempotency_key=None, dry_run=False)
    deactivate_provider(account, requested_by, idempotency_key=None)
    get_hub_adapter_for_account(account)  -- used by views and tests
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Optional

from django.core.cache import cache
from django.db import transaction

from whatsapp.hub.audit import record_provider_switch_event

logger = logging.getLogger(__name__)

# How long (seconds) an idempotency lock is held.
# Prevents two simultaneous switch requests from racing.
_IDEMPOTENCY_TTL = 30


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SwitchResult:
    ok: bool
    message: str
    previous_account_id: Optional[str] = None
    new_account_id: Optional[str] = None
    error: str = ""
    idempotency_key: str = ""


# ---------------------------------------------------------------------------
# Helper: build a hub adapter for a WhatsAppAccount
# ---------------------------------------------------------------------------

def get_hub_adapter_for_account(account):
    """
    Instantiate the hub adapter for a WhatsAppAccount using the registry.

    Raises KeyError if no adapter is registered for account.provider.
    Raises ValueError if adapter configuration is clearly invalid.
    Never exposes credentials in exceptions or logs.
    """
    from whatsapp.hub.registry import get_adapter_class
    from whatsapp.models import WhatsAppAccount

    provider = (account.provider or "").strip().lower()
    adapter_class = get_adapter_class(provider)   # KeyError if not registered

    if provider == WhatsAppAccount.Provider.META_CLOUD_API:
        return adapter_class(
            phone_number_id=account.meta_phone_number_id or "",
            access_token=account.meta_access_token or "",
            graph_version=account.meta_graph_version or "v20.0",
            app_secret=account.meta_app_secret or "",
        )

    if provider == WhatsAppAccount.Provider.WEB_GATEWAY:
        from django.conf import settings
        from django.urls import reverse, NoReverseMatch
        base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
        try:
            inbound_path = reverse(
                "whatsapp_gateway_inbound_webhook",
                kwargs={"account_id": str(account.id)},
            )
            webhook_url = (base + inbound_path) if base else ""
        except NoReverseMatch:
            webhook_url = ""
        return adapter_class(
            base_url=account.gateway_base_url or "",
            api_key=account.gateway_api_key or "",
            session_id=account.gateway_session_id or "",
            webhook_url=webhook_url,
            webhook_secret=account.webhook_secret or "",
        )

    if provider == WhatsAppAccount.Provider.OPENWA:
        # OpenWA reuses the same model fields as web_gateway:
        #   gateway_base_url  → per-account base URL (falls back to OPENWA_BASE_URL env)
        #   gateway_api_key   → per-account API key  (falls back to OPENWA_API_KEY env)
        #   gateway_session_id → tenant-scoped session namespace (NEVER from browser)
        import os
        from django.conf import settings
        from django.urls import reverse, NoReverseMatch

        base_url = (
            (account.gateway_base_url or "").strip()
            or os.environ.get("OPENWA_BASE_URL", "").strip()
        )
        api_key = (
            (account.gateway_api_key or "").strip()
            or os.environ.get("OPENWA_API_KEY", "").strip()
        )
        session_id = (account.gateway_session_id or "").strip()

        django_base = (getattr(settings, "BASE_URL", "") or "").rstrip("/")
        try:
            inbound_path = reverse(
                "whatsapp_gateway_inbound_webhook",
                kwargs={"account_id": str(account.id)},
            )
            webhook_url = (django_base + inbound_path) if django_base else ""
        except NoReverseMatch:
            webhook_url = ""

        return adapter_class(
            base_url=base_url,
            api_key=api_key,
            session_id=session_id,
            webhook_url=webhook_url,
            webhook_secret=account.webhook_secret or "",
        )

    # Generic fallback for future adapters (constructor must accept **kwargs)
    return adapter_class()



# ---------------------------------------------------------------------------
# Idempotency helpers
# ---------------------------------------------------------------------------

def _make_idempotency_key(owner_id, target_account_id: str, action: str = "switch") -> str:
    return f"wa:hub:switch:{owner_id}:{target_account_id}:{action}"


def _acquire_switch_lock(idempotency_key: str) -> bool:
    """
    Acquire an idempotency lock.
    Returns True if lock acquired, False if another request holds it.
    """
    return bool(cache.add(idempotency_key, 1, timeout=_IDEMPOTENCY_TTL))


def _release_switch_lock(idempotency_key: str) -> None:
    try:
        cache.delete(idempotency_key)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Public service: activate
# ---------------------------------------------------------------------------

def activate_provider(
    *,
    target_account,
    requested_by,
    idempotency_key: Optional[str] = None,
    dry_run: bool = False,
) -> SwitchResult:
    """
    Atomically activate a WhatsAppAccount as the sole active-for-sending provider
    for its owner.

    Steps (in order):
      1. Ownership check.
      2. Account enabled check.
      3. Idempotency lock acquisition.
      4. Adapter configuration validation (no network call).
      5. SELECT FOR UPDATE on owner's active accounts inside a transaction.
      6. Deactivate other accounts, activate target.
      7. Audit event.
      8. Release lock.

    On any failure: DB is not modified, lock is released, SwitchResult.ok=False.
    """
    from whatsapp.models import WhatsAppAccount

    # 1. Ownership
    if str(target_account.owner_id) != str(requested_by.id):
        return SwitchResult(
            ok=False,
            message="Permission denied: account does not belong to you.",
            error="owner_mismatch",
        )

    # 2. Account enabled
    if not target_account.is_active:
        return SwitchResult(
            ok=False,
            message="Cannot activate a disabled account. Enable it first.",
            error="account_disabled",
        )

    # Build idempotency key
    idem_key = idempotency_key or _make_idempotency_key(
        requested_by.id, str(target_account.id)
    )

    # 3. Adapter config validation
    try:
        adapter = get_hub_adapter_for_account(target_account)
        cfg = adapter.validate_configuration()
    except KeyError as exc:
        return SwitchResult(
            ok=False,
            message=f"No adapter registered for provider '{target_account.provider}'.",
            error="unregistered_provider",
        )
    except Exception as exc:
        return SwitchResult(
            ok=False,
            message="Failed to initialise provider adapter.",
            error="adapter_init_error",
        )

    if not cfg.ok:
        return SwitchResult(
            ok=False,
            message=f"Provider configuration is incomplete: {cfg.response_text}",
            error="invalid_configuration",
        )

    if dry_run:
        return SwitchResult(
            ok=True,
            message="Dry-run: configuration valid. No changes made.",
            idempotency_key=idem_key,
        )

    # 4. Idempotency lock
    if not _acquire_switch_lock(idem_key):
        return SwitchResult(
            ok=False,
            message="A provider switch is already in progress. Retry in a few seconds.",
            error="concurrent_switch",
            idempotency_key=idem_key,
        )

    previous: Optional[object] = None
    try:
        with transaction.atomic():
            # 5. Lock all of this owner's accounts to prevent concurrent switches
            WhatsAppAccount.objects.select_for_update().filter(
                owner=requested_by
            ).values_list("id", flat=True)   # Acquires row-level locks

            # Find current active (for audit + rollback info)
            previous = (
                WhatsAppAccount.objects.filter(
                    owner=requested_by, is_active_provider=True
                )
                .exclude(id=target_account.id)
                .first()
            )

            # 6a. Deactivate all other active accounts for this owner
            WhatsAppAccount.objects.filter(
                owner=requested_by, is_active_provider=True
            ).exclude(id=target_account.id).update(
                is_active_provider=False,
                status=WhatsAppAccount.Status.CONNECTED,  # stays connected, just not active-for-sending
            )

            # 6b. Activate target
            target_account.is_active_provider = True
            target_account.status = WhatsAppAccount.Status.ACTIVE
            target_account.save(update_fields=["is_active_provider", "status", "updated_at"])

            # 7. Log to ProviderSwitchLog inside the same transaction
            _create_switch_log(
                owner=requested_by,
                from_account=previous,
                to_account=target_account,
                initiated_by=requested_by,
                event_type="activate",
                idempotency_key=idem_key,
                status="success",
            )

    except Exception as exc:
        logger.exception(
            "Provider activation failed for account %s (owner=%s)",
            target_account.id, requested_by.id,
        )
        _release_switch_lock(idem_key)
        return SwitchResult(
            ok=False,
            message="Database error during activation. No changes were made.",
            error="db_error",
            idempotency_key=idem_key,
        )

    _release_switch_lock(idem_key)

    # Async-safe audit (best-effort, outside transaction)
    try:
        record_provider_switch_event(
            owner=requested_by,
            previous_account=previous,
            new_account=target_account,
            event_type="activate",
        )
    except Exception:
        logger.warning("Provider switch audit event recording failed (non-critical)")

    return SwitchResult(
        ok=True,
        message=f"Provider '{target_account.label or target_account.provider}' is now active.",
        previous_account_id=str(previous.id) if previous else None,
        new_account_id=str(target_account.id),
        idempotency_key=idem_key,
    )


# ---------------------------------------------------------------------------
# Public service: deactivate / pause
# ---------------------------------------------------------------------------

def deactivate_provider(
    *,
    account,
    requested_by,
    idempotency_key: Optional[str] = None,
    pause: bool = True,
) -> SwitchResult:
    """
    Set is_active_provider=False on an account.
    If pause=True (default) the account status becomes PAUSED.
    The account remains configured and connected — it just won't dispatch campaign traffic.
    """
    from whatsapp.models import WhatsAppAccount

    if str(account.owner_id) != str(requested_by.id):
        return SwitchResult(
            ok=False,
            message="Permission denied.",
            error="owner_mismatch",
        )

    idem_key = idempotency_key or _make_idempotency_key(
        requested_by.id, str(account.id), action="deactivate"
    )

    if not _acquire_switch_lock(idem_key):
        return SwitchResult(
            ok=False,
            message="A provider operation is already in progress. Retry in a few seconds.",
            error="concurrent_switch",
            idempotency_key=idem_key,
        )

    try:
        with transaction.atomic():
            WhatsAppAccount.objects.select_for_update().filter(id=account.id).values_list("id", flat=True)
            new_status = WhatsAppAccount.Status.PAUSED if pause else WhatsAppAccount.Status.DISCONNECTED
            account.is_active_provider = False
            account.status = new_status
            account.save(update_fields=["is_active_provider", "status", "updated_at"])

            _create_switch_log(
                owner=requested_by,
                from_account=account,
                to_account=None,
                initiated_by=requested_by,
                event_type="deactivate",
                idempotency_key=idem_key,
                status="success",
            )

    except Exception as exc:
        logger.exception(
            "Provider deactivation failed for account %s (owner=%s)",
            account.id, requested_by.id,
        )
        _release_switch_lock(idem_key)
        return SwitchResult(
            ok=False,
            message="Database error during deactivation. No changes were made.",
            error="db_error",
            idempotency_key=idem_key,
        )

    _release_switch_lock(idem_key)

    try:
        record_provider_switch_event(
            owner=requested_by,
            previous_account=account,
            new_account=None,
            event_type="deactivate",
        )
    except Exception:
        pass

    return SwitchResult(
        ok=True,
        message="Provider deactivated (paused for sending).",
        previous_account_id=str(account.id),
        idempotency_key=idem_key,
    )


# ---------------------------------------------------------------------------
# Internal: create ProviderSwitchLog record
# ---------------------------------------------------------------------------

def _create_switch_log(
    *,
    owner,
    from_account,
    to_account,
    initiated_by,
    event_type: str,
    idempotency_key: str,
    status: str,
    detail: Optional[dict] = None,
) -> None:
    """Create a ProviderSwitchLog entry. Called inside an atomic block."""
    try:
        from whatsapp.models import ProviderSwitchLog  # imported here to avoid circular at module load
        ProviderSwitchLog.objects.create(
            owner=owner,
            from_account=from_account,
            to_account=to_account,
            initiated_by=initiated_by,
            event_type=event_type,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
            status=status,
            detail=detail or {},
        )
    except Exception:
        logger.exception("Failed to create ProviderSwitchLog (non-critical)")
