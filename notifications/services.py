from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from notifications.models import DeliveryLog, Notification, NotificationTemplate

logger = logging.getLogger(__name__)


def _company_from_user(user):
    return getattr(getattr(user, "userprofile", None), "company", None)


def _branch_from_user(user):
    profile = getattr(user, "userprofile", None)
    branch = getattr(profile, "branch", None)
    if branch is not None:
        return branch
    return getattr(user, "branch", None)


def _render(template: str, context: dict) -> str:
    if not template:
        return ""
    try:
        return template.format(**context)
    except (KeyError, IndexError, ValueError):
        return template


class NotificationService:
    """Central notification engine.

    Business modules call ``notification_service.send(...)`` without ever
    touching SMS / WhatsApp / email provider code. The service:

    1. Resolves the template (optional).
    2. Applies idempotency / duplicate protection.
    3. Persists the notification (status=queued).
    4. Routes the notification through the ChannelRouter.
    5. Writes a DeliveryLog entry per channel attempt.
    """

    def __init__(self, router=None):
        # Lazy import to avoid circular dependency at module load.
        if router is None:
            from notifications.routing import ChannelRouter

            router = ChannelRouter()
        self.router = router

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def send(
        self,
        *,
        recipient,
        title: str = "",
        message: str = "",
        type: str = Notification.Type.INFO,
        priority: str = Notification.Priority.MEDIUM,
        source: str = "",
        entity_type: str = "",
        entity_id: str = "",
        action_url: str = "",
        company=None,
        branch=None,
        scheduled_at=None,
        dedupe_key: str = "",
        data: dict | None = None,
        template: str | NotificationTemplate = None,
        template_context: dict | None = None,
        channels: list[str] | None = None,
    ) -> Notification:
        """Create and deliver a notification.

        Returns the persisted ``Notification`` instance. If ``dedupe_key``
        is provided and an identical notification already exists, the
        existing notification is returned instead of creating a duplicate.
        """
        if recipient is None:
            raise ValueError("recipient is required")

        type = self._normalize_type(type)
        priority = self._normalize_priority(priority)

        # Resolve template if provided.
        template_obj = None
        if template is not None:
            template_obj = self._resolve_template(template, type, priority)

        title_resolved = title
        message_resolved = message
        action_url_resolved = action_url
        if template_obj is not None:
            ctx = template_context or {}
            title_resolved = _render(template_obj.title_template, ctx) or title_resolved
            message_resolved = _render(template_obj.body_template, ctx) or message_resolved
            action_url_resolved = (
                _render(template_obj.action_url_template, ctx) or action_url_resolved
            )
            if not type or type == Notification.Type.INFO:
                type = template_obj.type
            if not priority or priority == Notification.Priority.MEDIUM:
                priority = template_obj.priority

        company = company or _company_from_user(recipient)
        branch = branch or _branch_from_user(recipient)

        data = dict(data or {})
        if template_obj is not None:
            data.setdefault("template_code", template_obj.code)

        # Idempotency / duplicate protection.
        if dedupe_key:
            existing = (
                Notification.objects.filter(
                    recipient=recipient,
                    dedupe_key=dedupe_key,
                )
                .order_by("-created_at")
                .first()
            )
            if existing is not None:
                logger.debug(
                    "Duplicate notification skipped for dedupe_key=%s recipient=%s",
                    dedupe_key,
                    getattr(recipient, "pk", recipient),
                )
                return existing

        with transaction.atomic():
            notification = Notification.objects.create(
                company=company,
                recipient=recipient,
                branch=branch,
                title=(title_resolved or "")[:200],
                message=message_resolved or "",
                type=type,
                priority=priority,
                status=Notification.Status.QUEUED,
                source=source or "",
                entity_type=entity_type or "",
                entity_id=entity_id or "",
                action_url=action_url_resolved or "",
                dedupe_key=dedupe_key or "",
                scheduled_at=scheduled_at,
                data=data,
            )

            # Route through the channel router (no external providers yet).
            self.router.route(notification, channels=channels)

        return notification

    def send_many(self, notifications: list[dict]) -> list[Notification]:
        """Send multiple notifications. Each dict is a kwargs dict for send."""
        results = []
        for payload in notifications:
            results.append(self.send(**payload))
        return results

    def mark_read(self, notification: Notification | int) -> Notification:
        if isinstance(notification, int):
            notification = Notification.objects.get(pk=notification)
        notification.mark_read()
        return notification

    def mark_all_read(self, recipient) -> int:
        now = timezone.now()
        updated = (
            Notification.objects.filter(recipient=recipient, read_at__isnull=True)
            .update(read_at=now)
        )
        return updated

    def cancel(self, notification: Notification | int, reason: str = "") -> Notification:
        if isinstance(notification, int):
            notification = Notification.objects.get(pk=notification)
        notification.status = Notification.Status.CANCELLED
        notification.save(update_fields=["status"])
        DeliveryLog.objects.filter(notification=notification).update(
            status=DeliveryLog.Status.PENDING,
            error=reason,
        )
        return notification

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _normalize_type(type_value: str) -> str:
        if not type_value:
            return Notification.Type.INFO
        if isinstance(type_value, Notification.Type):
            return type_value.value
        value = str(type_value).strip().lower()
        for choice in Notification.Type.choices:
            if choice[0] == value or choice[1].lower() == value:
                return choice[0]
        logger.warning("Unknown notification type %r, defaulting to info", type_value)
        return Notification.Type.INFO

    @staticmethod
    def _normalize_priority(priority_value: str) -> str:
        if not priority_value:
            return Notification.Priority.MEDIUM
        if isinstance(priority_value, Notification.Priority):
            return priority_value.value
        value = str(priority_value).strip().lower()
        for choice in Notification.Priority.choices:
            if choice[0] == value or choice[1].lower() == value:
                return choice[0]
        logger.warning(
            "Unknown notification priority %r, defaulting to medium", priority_value
        )
        return Notification.Priority.MEDIUM

    @staticmethod
    def _resolve_template(template, type_default: str, priority_default: str):
        if isinstance(template, NotificationTemplate):
            return template
        if isinstance(template, str):
            qs = NotificationTemplate.objects.filter(code=template, is_active=True)
            return qs.first()
        return None


# Singleton service instance for easy import by business modules.
notification_service = NotificationService()


def notify_user(
    *,
    user,
    title: str = "",
    body: str = "",
    level: str = "info",
    data: dict | None = None,
) -> Notification:
    """Convenience wrapper used by business modules.

    Maps ``level`` to ``priority`` and delegates to the singleton
    ``notification_service`` instance.
    """
    priority_map = {
        "critical": Notification.Priority.CRITICAL,
        "high": Notification.Priority.HIGH,
        "error": Notification.Priority.HIGH,
        "warning": Notification.Priority.HIGH,
        "success": Notification.Priority.MEDIUM,
        "info": Notification.Priority.MEDIUM,
        "reminder": Notification.Priority.MEDIUM,
        "marketing": Notification.Priority.LOW,
        "transactional": Notification.Priority.MEDIUM,
        "action_required": Notification.Priority.CRITICAL,
    }
    type_map = {
        "critical": Notification.Type.ERROR,
        "error": Notification.Type.ERROR,
        "warning": Notification.Type.WARNING,
        "success": Notification.Type.SUCCESS,
        "info": Notification.Type.INFO,
        "reminder": Notification.Type.REMINDER,
        "marketing": Notification.Type.MARKETING,
        "transactional": Notification.Type.TRANSACTIONAL,
        "action_required": Notification.Type.ACTION_REQUIRED,
    }
    priority = priority_map.get(level, Notification.Priority.MEDIUM)
    notif_type = type_map.get(level, Notification.Type.INFO)

    return notification_service.send(
        recipient=user,
        title=title,
        message=body,
        type=notif_type,
        priority=priority,
        data=data or {},
    )