"""
whatsapp.hub.audit
==================
Audit trail for provider switch events.

SECURITY:
  - Never log access tokens, session data, or message content.
  - Only log account IDs and provider keys (non-sensitive metadata).
"""
from __future__ import annotations

import logging
from typing import Optional

from django.utils import timezone

logger = logging.getLogger(__name__)


def record_provider_switch_event(
    *,
    owner,
    previous_account,
    new_account,
    event_type: str = "activate",
    detail: str = "",
) -> None:
    """
    Record a provider switch/deactivation audit event.

    Tries the platform audit_logs app first; falls back to structured logging.
    Non-blocking: exceptions are caught and logged at WARNING level.

    NEVER includes tokens, secrets, session keys, or message body content.
    """
    # Build safe, non-sensitive event payload
    prev_id       = str(previous_account.id)       if previous_account else None
    prev_provider = previous_account.provider       if previous_account else None
    prev_label    = (previous_account.label or "")  if previous_account else ""

    new_id        = str(new_account.id)             if new_account else None
    new_provider  = new_account.provider            if new_account else None
    new_label     = (new_account.label or "")       if new_account else ""

    event_payload = {
        "event":                f"whatsapp_provider_{event_type}",
        "owner_id":             str(owner.id),
        "owner_username":       getattr(owner, "username", str(owner.id)),
        "previous_account_id":  prev_id,
        "previous_provider":    prev_provider,
        "previous_label":       prev_label,
        "new_account_id":       new_id,
        "new_provider":         new_provider,
        "new_label":            new_label,
        "detail":               detail,
        "timestamp":            timezone.now().isoformat(),
    }

    # Attempt to persist via platform audit_logs app
    try:
        from audit_logs.models import AuditLog  # type: ignore[import]
        AuditLog.objects.create(
            user=owner,
            action=f"whatsapp_provider_{event_type}",
            extra=event_payload,
        )
        return
    except ImportError:
        # Platform audit_logs app not available — use structured log
        pass
    except Exception:
        logger.warning(
            "Failed to write WhatsApp provider switch to audit_logs app "
            "(owner=%s event=%s); falling back to log.",
            owner.id, event_type,
        )

    # Structured fallback log (safe — no secrets)
    logger.info(
        "WA_HUB_AUDIT | owner=%s event=%s prev_account=%s prev_provider=%s "
        "new_account=%s new_provider=%s",
        owner.id, event_type,
        prev_id, prev_provider,
        new_id, new_provider,
    )
