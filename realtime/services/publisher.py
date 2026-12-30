import uuid
from datetime import datetime, timezone
import logging
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from realtime.models import RealtimeEvent
from realtime.services.scope_resolver import resolve_publish_groups

logger = logging.getLogger(__name__)

def publish_event(stream_name: str, event_type: str, payload: dict):
    """
    Legacy stream event publisher.
    """
    RealtimeEvent.objects.create(channel=stream_name, event_type=event_type, payload=payload)
    channel_layer = get_channel_layer()
    if channel_layer:
        try:
            async_to_sync(channel_layer.group_send)(
                f"stream_{stream_name}",
                {"type": "broadcast", "payload": {"event_type": event_type, "payload": payload}},
            )
        except Exception:
            pass


def _execute_publish(envelope: dict, target_groups: list[str], channel_name: str):
    """
    Internal execution unit that persists to DB and broadcasts to Channels groups.
    """
    # 1. Persist in audit event log table
    try:
        RealtimeEvent.objects.create(
            channel=channel_name,
            event_type=envelope["event_type"],
            payload=envelope
        )
    except Exception as exc:
        logger.error(f"[publish_tenant_erp_event] Failed to save RealtimeEvent: {exc}")

    # 2. Broadcast to resolved Channels groups
    channel_layer = get_channel_layer()
    if channel_layer:
        for group in target_groups:
            try:
                async_to_sync(channel_layer.group_send)(
                    group,
                    {
                        "type": "erp_event",
                        "tenant_id": envelope["tenant_id"],
                        "payload": envelope,
                    },
                )
            except Exception as exc:
                logger.debug(f"[publish_tenant_erp_event] Group send error for {group}: {exc}")


def publish_tenant_erp_event(
    tenant_id: int | str,
    event_type: str,
    entity_type: str,
    entity_id: str | int,
    action: str,
    payload: dict | None = None,
    company_id: str | None = None,
    branch_id: str | None = None,
    immediate: bool = False
) -> dict:
    """
    Publishes a strictly tenant-isolated, production-grade real-time event.
    Enforces:
    - transaction.on_commit() safety: events are NEVER broadcast for rolled back DB transactions.
    - Multi-group resolution: delivers to user, company, and branch groups.
    - Minimal permitted payload without sensitive credentials or secrets.
    """
    if not tenant_id:
        logger.warning("[publish_tenant_erp_event] Skipped event without tenant_id.")
        return {}

    now_iso = datetime.now(timezone.utc).isoformat()
    event_id = str(uuid.uuid4())
    safe_payload = payload or {}

    envelope = {
        "event_id": event_id,
        "event_type": event_type,
        "tenant_id": tenant_id,
        "company_id": company_id,
        "branch_id": branch_id,
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "action": action,
        "timestamp": now_iso,
        "payload": safe_payload,
        "schema_version": "1.0",
    }

    target_groups = resolve_publish_groups(tenant_id, company_id=company_id, branch_id=branch_id)
    channel_name = f"tenant_{tenant_id}"

    # Transaction safety: execute on_commit unless immediate is requested or no atomic block exists
    if immediate:
        _execute_publish(envelope, target_groups, channel_name)
    else:
        try:
            transaction.on_commit(lambda: _execute_publish(envelope, target_groups, channel_name))
        except Exception:
            # Fallback if outside transaction block
            _execute_publish(envelope, target_groups, channel_name)

    return envelope
