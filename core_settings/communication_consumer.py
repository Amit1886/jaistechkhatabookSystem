"""
Company Communication WebSocket Consumer.
Provides real-time chat, video messages, and status updates with strict tenant,
company, and channel membership verification.
"""
import json
import logging
import time
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)


class CompanyCommunicationConsumer(AsyncJsonWebsocketConsumer):
    _presence_sessions = {}
    PRESENCE_TTL_SECONDS = 90

    def _presence_cache_key(self, user_id):
        return f"comm_presence_sessions:{user_id}"

    def _get_sessions(self, user_id):
        now = time.time()
        raw = cache.get(self._presence_cache_key(user_id))
        if raw is None:
            raw = self._presence_sessions.get(user_id, {})
        pruned = {k: v for k, v in raw.items() if (now - v.get("epoch", now)) <= self.PRESENCE_TTL_SECONDS}
        return pruned

    def _save_sessions(self, user_id, sessions):
        if sessions:
            self._presence_sessions[user_id] = sessions
            cache.set(self._presence_cache_key(user_id), sessions, timeout=180)
        else:
            self._presence_sessions.pop(user_id, None)
            cache.delete(self._presence_cache_key(user_id))

    async def connect(self):
        self.user = self.scope.get("user")
        if not getattr(self.user, "is_authenticated", False):
            await self.close()
            return

        # Extract channel_id from URL
        self.channel_id = self.scope.get("url_route", {}).get("kwargs", {}).get("channel_id")
        if not self.channel_id:
            await self.close()
            return

        # Verify membership and tenant boundary asynchronously
        is_authorized = await self.verify_channel_access(self.user, self.channel_id)
        if not is_authorized:
            await self.close()
            return

        self.room_group_name = f"company_chat_{self.channel_id}"
        if hasattr(self, "channel_layer") and self.channel_layer:
            await self.channel_layer.group_add(self.room_group_name, self.channel_name)

        await self.accept()
        sessions = self._get_sessions(self.user.id)
        sessions[self.channel_name] = {"status": "online", "epoch": time.time(), "ts": timezone.now().isoformat()}
        self._save_sessions(self.user.id, sessions)
        if hasattr(self, "channel_layer") and self.channel_layer:
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "presence_update",
                    "user_id": self.user.id,
                    "status": "online",
                    "last_seen": None,
                    "active_sessions": len(sessions),
                },
            )

    async def disconnect(self, close_code):
        if getattr(self, "user", None) and getattr(self.user, "is_authenticated", False):
            sessions = self._get_sessions(self.user.id)
            sessions.pop(self.channel_name, None)
            self._save_sessions(self.user.id, sessions)
            if hasattr(self, "channel_layer") and self.channel_layer and getattr(self, "room_group_name", None):
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        "type": "presence_update",
                        "user_id": self.user.id,
                        "status": "online" if sessions else "offline",
                        "last_seen": None if sessions else timezone.now().isoformat(),
                        "active_sessions": len(sessions),
                    },
                )
        if hasattr(self, "channel_layer") and self.channel_layer and getattr(self, "room_group_name", None):
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive_json(self, content):
        """
        Handles incoming real-time messages from WebSocket client.
        """
        msg_type = content.get("type", "message")
        
        if msg_type == "ack_delivery":
            msg_id = content.get("message_id")
            if msg_id and await self.ack_delivery(self.user, self.channel_id, msg_id):
                if hasattr(self, "channel_layer") and self.channel_layer:
                    await self.channel_layer.group_send(
                        self.room_group_name,
                        {
                            "type": "chat_delivery",
                            "message_id": str(msg_id),
                            "recipient_id": self.user.id,
                            "status": "Delivered",
                        }
                    )
            return

        if msg_type in ("call_ring", "call_accept", "call_decline", "call_offer", "call_answer", "call_ice", "call_hangup", "call_mute"):
            if hasattr(self, "channel_layer") and self.channel_layer:
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        "type": "call_signal",
                        "signal_type": msg_type,
                        "sender_id": self.user.id,
                        "sender_name": self.user.get_full_name() or self.user.username,
                        "payload": content.get("payload", {}),
                    },
                )
            return

        if msg_type == "presence":
            status = "away" if content.get("status") == "away" else "online"
            sessions = self._get_sessions(self.user.id)
            sessions[self.channel_name] = {"status": status, "epoch": time.time(), "ts": timezone.now().isoformat()}
            self._save_sessions(self.user.id, sessions)
            if hasattr(self, "channel_layer") and self.channel_layer:
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        "type": "presence_update",
                        "user_id": self.user.id,
                        "status": status,
                        "last_seen": None,
                        "active_sessions": len(sessions),
                    },
                )
            return

        if msg_type == "typing":
            if hasattr(self, "channel_layer") and self.channel_layer:
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        "type": "chat_typing",
                        "user_id": self.user.id,
                        "user": self.user.get_full_name() or self.user.username,
                        "is_typing": bool(content.get("is_typing", True)),
                    }
                )
            return

        text = content.get("message", "").strip()
        if not text:
            return

        # Save message to database
        saved_msg = await self.save_message(self.user, self.channel_id, text)
        if not saved_msg:
            return

        # Broadcast to channel group
        if hasattr(self, "channel_layer") and self.channel_layer:
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    "type": "chat_message",
                    "id": str(saved_msg["id"]),
                    "sender_id": self.user.id,
                    "sender": self.user.get_full_name() or self.user.username,
                    "text": saved_msg["text"],
                    "message_type": saved_msg["message_type"],
                    "created_at": saved_msg["created_at"],
                }
            )

    async def chat_message(self, event):
        await self.send_json(event)

    async def presence_update(self, event):
        await self.send_json({
            "type": "presence_update",
            "user_id": event.get("user_id"),
            "status": event.get("status"),
            "last_seen": event.get("last_seen"),
            "active_sessions": event.get("active_sessions", 0),
        })

    async def chat_typing(self, event):
        await self.send_json(event)

    async def chat_delivery(self, event):
        await self.send_json(event)

    async def chat_message_edited(self, event):
        await self.send_json(event)

    async def chat_message_deleted(self, event):
        await self.send_json(event)

    async def chat_reaction_updated(self, event):
        await self.send_json(event)

    async def call_signal(self, event):
        await self.send_json(event)

    @database_sync_to_async
    def ack_delivery(self, user, channel_id, message_id):
        from apps.platform.workforce.models import TeamMessage, TeamMessageDelivery
        try:
            msg = TeamMessage.objects.filter(
                id=message_id,
                channel_id=channel_id,
                is_active=True,
            ).select_related("sender__user").first()
            if not msg:
                return False
            if msg.sender and msg.sender.user_id == user.id:
                return False
            TeamMessageDelivery.objects.get_or_create(message=msg, recipient=user)
            return True
        except Exception as e:
            logger.error(f"Error acknowledging delivery: {e}")
            return False

    @database_sync_to_async
    def verify_channel_access(self, user, channel_id):
        from apps.platform.workforce.models import TeamChannel
        from apps.platform.identity.models import TenantMembership
        from portal.models import PortalUser

        try:
            channel = TeamChannel.objects.filter(id=channel_id, is_active=True).first()
            if not channel:
                return False

            if getattr(user, "is_superuser", False):
                return True

            cfg = channel.config or {}
            # Check if this is a Customer Support Channel
            if cfg.get("channel_kind") == "CUSTOMER_SUPPORT":
                portal_user = PortalUser.objects.filter(id=cfg.get("customer_id"), is_active=True).first()
                # If customer themselves
                if portal_user and (portal_user.owner_id == user.id or portal_user.username == user.username):
                    return True
                # If company staff or owner
                if user.id in cfg.get("members", []) or cfg.get("owner_id") == user.id:
                    return True

            # Verify user has active membership in the channel's tenant
            has_membership = TenantMembership.objects.filter(
                tenant=channel.tenant,
                user=user,
                is_active=True,
            ).exists()
            if not has_membership:
                return False

            # If private direct or group, verify user is in config.members
            ch_type = channel.channel_type or "PUBLIC"
            if ch_type in ("DIRECT", "GROUP"):
                members = cfg.get("members", [])
                if user.id not in members and cfg.get("created_by") != user.id and cfg.get("owner_id") != user.id:
                    return False

            return True
        except Exception as e:
            logger.error(f"Error checking channel access: {e}")
            return False

    @database_sync_to_async
    def save_message(self, user, channel_id, text):
        from apps.platform.workforce.models import TeamChannel, TeamMessage, EmployeeProfile
        from notifications.models import Notification
        from django.contrib.auth import get_user_model

        try:
            channel = TeamChannel.objects.get(id=channel_id, is_active=True)
            sender_profile = EmployeeProfile.objects.filter(tenant=channel.tenant, user=user).first()
            if not sender_profile:
                # Create a proxy EmployeeProfile so sender foreign key constraint is satisfied
                sender_code = f"USER-{user.username[:6].upper()}-{user.id}"
                sender_profile = EmployeeProfile.objects.create(
                    tenant=channel.tenant,
                    user=user,
                    employee_code=sender_code,
                    worker_type="EXTERNAL",
                    lifecycle_status="ACTIVE",
                    is_active=True,
                    metadata={"is_chat_proxy": True},
                )

            msg = TeamMessage.objects.create(
                tenant=channel.tenant,
                channel=channel,
                sender=sender_profile,
                message=text,
                message_type="TEXT",
                is_active=True,
            )
            channel.updated_at = timezone.now()
            channel.save(update_fields=["updated_at"])

            # Create notification for other members
            cfg = channel.config or {}
            members = cfg.get("members", [])
            User = get_user_model()
            recipients = User.objects.filter(id__in=members).exclude(id=user.id)
            for rec in recipients:
                Notification.objects.create(
                    recipient=rec,
                    title=f"New Message from {user.get_full_name() or user.username}",
                    message=text[:120],
                    type="info",
                    priority="normal",
                    status="unread",
                    action_url=f"/company/communication/?channel_id={channel.id}",
                    dedupe_key=f"ws_msg_{msg.id}_{rec.id}",
                )

            return {
                "id": msg.id,
                "text": msg.message,
                "message_type": msg.message_type,
                "created_at": msg.created_at.strftime("%I:%M %p"),
            }
        except Exception as e:
            logger.error(f"Error saving chat message: {e}")
            return None

