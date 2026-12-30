from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):
    """Central notification record produced by the NotificationEngine.

    Business modules trigger notifications through ``NotificationService.send``
    and never reach the channel providers (SMS / WhatsApp / email) directly.
    """

    class Type(models.TextChoices):
        INFO = "info", "Info"
        SUCCESS = "success", "Success"
        WARNING = "warning", "Warning"
        ERROR = "error", "Error"
        REMINDER = "reminder", "Reminder"
        ACTION_REQUIRED = "action_required", "Action Required"
        MARKETING = "marketing", "Marketing"
        TRANSACTIONAL = "transactional", "Transactional"

    class Priority(models.TextChoices):
        CRITICAL = "critical", "Critical"
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENDING = "sending", "Sending"
        SENT = "sent", "Sent"
        DELIVERED = "delivered", "Delivered"
        READ = "read", "Read"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    company = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        db_index=True,
    )
    branch = models.ForeignKey(
        "retail_os.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )

    title = models.CharField(max_length=200, blank=True, default="")
    message = models.TextField(blank=True, default="")

    type = models.CharField(
        max_length=20,
        choices=Type.choices,
        default=Type.INFO,
        db_index=True,
    )
    priority = models.CharField(
        max_length=12,
        choices=Priority.choices,
        default=Priority.MEDIUM,
        db_index=True,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.QUEUED,
        db_index=True,
    )

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    scheduled_at = models.DateTimeField(null=True, blank=True, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True, db_index=True)

    source = models.CharField(max_length=80, blank=True, default="", db_index=True)
    entity_type = models.CharField(max_length=80, blank=True, default="", db_index=True)
    entity_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    action_url = models.CharField(max_length=512, blank=True, default="")

    dedupe_key = models.CharField(max_length=160, blank=True, default="", db_index=True)

    data = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "recipient", "read_at"]),
            models.Index(fields=["recipient", "created_at"]),
            models.Index(fields=["recipient", "type", "read_at"]),
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["dedupe_key"]),
        ]

    def mark_read(self):
        if not self.read_at:
            self.read_at = timezone.now()
            self.save(update_fields=["read_at"])

    def __str__(self) -> str:
        return f"{self.recipient_id}:{self.title or self.type}"


class NotificationTemplate(models.Model):
    """Reusable template used by the ChannelRouter to render messages.

    Templates are keyed by ``code`` so business modules can trigger a
    notification with just ``code`` + context variables.
    """

    code = models.CharField(max_length=80, unique=True, db_index=True)
    name = models.CharField(max_length=160, blank=True, default="")
    type = models.CharField(
        max_length=20,
        choices=Notification.Type.choices,
        default=Notification.Type.INFO,
    )
    priority = models.CharField(
        max_length=12,
        choices=Notification.Priority.choices,
        default=Notification.Priority.MEDIUM,
    )
    title_template = models.CharField(max_length=200, blank=True, default="")
    body_template = models.TextField(blank=True, default="")
    action_url_template = models.CharField(max_length=512, blank=True, default="")

    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class DeliveryLog(models.Model):
    """Tracks every channel delivery attempt for a notification.

    External providers (SMS / WhatsApp / email) are not implemented yet.
    When they are, the ChannelRouter will append a row here per attempt.
    """

    class Channel(models.TextChoices):
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"
        EMAIL = "email", "Email"
        IN_APP = "in_app", "In App"
        PUSH = "push", "Push"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"
        RETRYING = "retrying", "Retrying"

    notification = models.ForeignKey(
        Notification,
        on_delete=models.CASCADE,
        related_name="channel_delivery_logs",
    )
    channel = models.CharField(max_length=16, choices=Channel.choices, db_index=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    provider = models.CharField(max_length=80, blank=True, default="")
    provider_message_id = models.CharField(max_length=128, blank=True, default="")
    error = models.TextField(blank=True, default="")

    attempts = models.PositiveSmallIntegerField(default=0)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["notification", "channel", "status"]),
            models.Index(fields=["channel", "status", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.notification_id}:{self.channel}:{self.status}"