from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer


class SupportTicketConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        self.ticket_id = int(self.scope["url_route"]["kwargs"]["ticket_id"])
        allowed, is_agent = await self._check_access(user, self.ticket_id)
        if not allowed:
            await self.close(code=4403)
            return

        self.is_agent = is_agent
        self.public_group = f"support_ticket_{self.ticket_id}_public"
        self.agent_group = f"support_ticket_{self.ticket_id}_agents"

        await self.channel_layer.group_add(self.public_group, self.channel_name)
        if self.is_agent:
            await self.channel_layer.group_add(self.agent_group, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "public_group"):
            await self.channel_layer.group_discard(self.public_group, self.channel_name)
        if getattr(self, "is_agent", False) and hasattr(self, "agent_group"):
            await self.channel_layer.group_discard(self.agent_group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        user = self.scope.get("user")
        allowed, is_agent = await self._check_access(user, self.ticket_id)
        if not allowed:
            await self.close(code=4403)
            return

        body = (content.get("body") or "").strip()
        if not body:
            await self.send_json({"ok": False, "error": "Message body is required."})
            return

        client_msg_id = (content.get("client_msg_id") or "").strip()[:64]
        is_internal = bool(content.get("is_internal", False)) and is_agent
        msg_data, created = await self._save_message(user, self.ticket_id, body, client_msg_id, is_internal, is_agent=is_agent)

        if created:
            target_group = self.agent_group if is_internal else self.public_group
            await self.channel_layer.group_send(
                target_group,
                {"type": "support.message", "message": msg_data},
            )
        else:
            await self.send_json({"ok": True, "created": False, "message": msg_data})

    async def support_message(self, event):
        await self.send_json({"ok": True, "created": True, "message": event["message"]})

    @database_sync_to_async
    def _check_access(self, user, ticket_id):
        from django.core.exceptions import PermissionDenied
        from accounts.views import _resolve_ticket_access
        try:
            _, is_agent = _resolve_ticket_access(user, ticket_id)
            return True, is_agent
        except PermissionDenied:
            return False, False
        except Exception:
            return False, False

    @database_sync_to_async
    def _save_message(self, user, ticket_id, body, client_msg_id, is_internal, is_agent=False):
        import uuid
        from django.db import transaction
        from django.utils import timezone
        from accounts.models import SupportMessage, SupportRequest

        ticket = SupportRequest.objects.get(id=ticket_id)
        cid = client_msg_id or uuid.uuid4().hex[:16]
        with transaction.atomic():
            msg, created = SupportMessage.objects.get_or_create(
                ticket=ticket,
                client_msg_id=cid,
                defaults={"sender": user, "body": body, "is_internal": is_internal},
            )
            if created and is_agent and not is_internal and ticket.first_response_at is None:
                ticket.first_response_at = timezone.now()
                ticket.save(update_fields=["first_response_at", "updated_at"])
        return {
            "id": msg.id,
            "sender": user.username,
            "body": msg.body,
            "is_internal": msg.is_internal,
            "client_msg_id": msg.client_msg_id,
        }, created
