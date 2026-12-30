import json
import logging
from channels.generic.websocket import AsyncJsonWebsocketConsumer

logger = logging.getLogger(__name__)

class StreamConsumer(AsyncJsonWebsocketConsumer):
    """
    Standard Realtime Stream Consumer for generic public channels (e.g. system_mode).
    """
    async def connect(self):
        self.stream_name = self.scope["url_route"]["kwargs"]["stream_name"]
        self.group_name = f"stream_{self.stream_name}"
        if self.channel_layer:
            await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if self.channel_layer:
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if self.channel_layer:
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "broadcast",
                    "payload": content,
                },
            )

    async def broadcast(self, event):
        await self.send_json(event["payload"])


try:
    from channels.db import database_sync_to_async
except Exception:
    database_sync_to_async = None

from realtime.services.scope_resolver import resolve_user_event_groups


class TenantERPEventConsumer(AsyncJsonWebsocketConsumer):
    """
    Tenant- & Company-Scoped, Authenticated Real-Time ERP Event Consumer for Billentra.
    Enforces:
    1. Mandatory authentication (anonymous clients rejected with 4401).
    2. Multi-tier tenant isolation: client subscribes to authorized company, branch, and user groups.
    3. Cross-tenant event rejection: clients cannot join or spy on other companies' events.
    4. Minimal, non-sensitive payload delivery.
    5. Heartbeat & client ping/pong support.
    """
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            logger.warning("[TenantERPEventConsumer] Unauthenticated connection attempt rejected.")
            await self.close(code=4401)
            return

        self.user = user
        if database_sync_to_async:
            scope_info = await database_sync_to_async(resolve_user_event_groups)(user)
        else:
            scope_info = resolve_user_event_groups(user)

        self.tenant_id = scope_info.get("tenant_id") or user.id
        self.company_id = scope_info.get("company_id")
        self.branch_id = scope_info.get("branch_id")
        self.user_id = user.id
        self.subscribed_groups = scope_info.get("allowed_groups", [f"tenant_erp_{user.id}"])

        if self.channel_layer:
            for group in self.subscribed_groups:
                await self.channel_layer.group_add(group, self.channel_name)

        await self.accept()
        await self.send_json({
            "event_type": "system.connected",
            "schema_version": "1.0",
            "tenant_id": self.tenant_id,
            "company_id": self.company_id,
            "branch_id": self.branch_id,
            "user_id": self.user_id,
            "subscribed_groups_count": len(self.subscribed_groups),
            "status": "connected",
            "message": f"Real-time ERP event channel active for tenant #{self.tenant_id}"
        })

    async def disconnect(self, close_code):
        if hasattr(self, "subscribed_groups") and self.channel_layer:
            for group in self.subscribed_groups:
                try:
                    await self.channel_layer.group_discard(group, self.channel_name)
                except Exception:
                    pass

    async def receive_json(self, content, **kwargs):
        # Handle ping heartbeat
        msg_type = content.get("type") or content.get("action")
        if msg_type == "ping":
            await self.send_json({"type": "pong", "timestamp": content.get("timestamp")})
            return

        # Server-side validation: clients are NOT allowed to broadcast arbitrary events
        # All authoritative events must originate from backend services/signals
        await self.send_json({
            "error": "Client broadcast disallowed. Authoritative events must originate from server."
        })

    async def erp_event(self, event):
        """
        Handler for tenant-scoped events sent via channel layer.
        """
        payload = event.get("payload", {})
        
        # Defense-in-depth: check tenant/user isolation
        target_tenant = str(event.get("tenant_id") or "")
        allowed_ids = {str(self.tenant_id), str(self.user_id)}
        if self.company_id:
            allowed_ids.add(str(self.company_id))
        
        # If target_tenant is explicitly defined and does not match any of the client's scopes, drop it
        if target_tenant and target_tenant not in allowed_ids and not getattr(self.user, "is_superuser", False):
            logger.error(
                f"[TenantERPEventConsumer] Tenant isolation violation prevented! Target: {target_tenant}, Allowed: {allowed_ids}"
            )
            return

        await self.send_json(payload)
