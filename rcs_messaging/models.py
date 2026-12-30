from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from whatsapp.fields import EncryptedTextField


class RCSProviderAccount(models.Model):
    class Environment(models.TextChoices):
        SANDBOX = "sandbox", "Sandbox"
        LIVE = "live", "Live"

    tenant = models.ForeignKey("platform_identity.Tenant", on_delete=models.CASCADE, related_name="rcs_provider_accounts")
    provider_code = models.CharField(max_length=48)
    environment = models.CharField(max_length=16, choices=Environment.choices, default=Environment.SANDBOX)
    encrypted_credentials = EncryptedTextField(blank=True, default="")
    webhook_secret = EncryptedTextField(blank=True, default="")
    is_active = models.BooleanField(default=False)
    health_status = models.CharField(max_length=24, default="unconfigured")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "provider_code", "environment"], name="rcs_tenant_provider_environment")]


class RCSBrand(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        VERIFICATION_SUBMITTED = "verification_submitted", "Verification submitted"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("platform_identity.Tenant", on_delete=models.CASCADE, related_name="rcs_brands")
    provider_account = models.ForeignKey(RCSProviderAccount, on_delete=models.PROTECT, related_name="brands")
    name = models.CharField(max_length=180)
    provider_brand_id = models.CharField(max_length=160, blank=True, default="")
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.DRAFT)
    authorization_evidence_ref = models.CharField(max_length=300, blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="rcs_brand_tenant_name")]


class RCSAgent(models.Model):
    class LaunchStatus(models.TextChoices):
        DRAFT = "draft", "Draft"
        SANDBOX = "sandbox", "Sandbox"
        LAUNCH_SUBMITTED = "launch_submitted", "Launch submitted"
        LAUNCHED = "launched", "Launched"
        REJECTED = "rejected", "Rejected"
        SUSPENDED = "suspended", "Suspended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    brand = models.ForeignKey(RCSBrand, on_delete=models.CASCADE, related_name="agents")
    name = models.CharField(max_length=180)
    provider_agent_id = models.CharField(max_length=160, blank=True, default="")
    launch_status = models.CharField(max_length=32, choices=LaunchStatus.choices, default=LaunchStatus.DRAFT)
    allowed_countries = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["brand", "name"], name="rcs_agent_brand_name")]


class RCSConsent(models.Model):
    class Channel(models.TextChoices):
        RCS = "rcs", "RCS"
        SMS = "sms", "SMS"

    tenant = models.ForeignKey("platform_identity.Tenant", on_delete=models.CASCADE, related_name="rcs_consents")
    recipient_hash = models.CharField(max_length=64)
    channel = models.CharField(max_length=8, choices=Channel.choices)
    purpose = models.CharField(max_length=80, default="transactional")
    opted_in = models.BooleanField(default=False)
    is_stopped = models.BooleanField(default=False)
    evidence = models.JSONField(default=dict, blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "recipient_hash", "channel", "purpose"], name="rcs_consent_tenant_recipient_channel_purpose")]


class RCSConversation(models.Model):
    tenant = models.ForeignKey("platform_identity.Tenant", on_delete=models.CASCADE, related_name="rcs_conversations")
    agent = models.ForeignKey(RCSAgent, on_delete=models.PROTECT, related_name="conversations")
    participant_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "agent", "participant_hash"], name="rcs_conversation_participant_once")]


class RCSMessage(models.Model):
    class Direction(models.TextChoices):
        INBOUND = "inbound", "Inbound"
        OUTBOUND = "outbound", "Outbound"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        VALIDATED = "validated", "Validated"
        QUEUED = "queued", "Queued"
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        DELIVERED = "delivered", "Delivered"
        READ = "read", "Read"
        FAILED = "failed", "Failed"
        EXPIRED = "expired", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(RCSConversation, on_delete=models.CASCADE, related_name="messages")
    direction = models.CharField(max_length=10, choices=Direction.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    payload = models.JSONField(default=dict)
    payload_hash = models.CharField(max_length=64)
    provider_message_id = models.CharField(max_length=160, blank=True, default="")
    idempotency_key = models.CharField(max_length=96, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["conversation", "idempotency_key"], name="rcs_message_idempotency_once")]


class RCSWebhookReceipt(models.Model):
    provider_account = models.ForeignKey(RCSProviderAccount, on_delete=models.PROTECT, related_name="webhook_receipts")
    provider_event_id = models.CharField(max_length=160)
    payload_hash = models.CharField(max_length=64)
    signature_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["provider_account", "provider_event_id"], name="rcs_provider_event_once")]


class RCSUsageRecord(models.Model):
    tenant = models.ForeignKey("platform_identity.Tenant", on_delete=models.CASCADE, related_name="rcs_usage_records")
    message = models.OneToOneField(RCSMessage, on_delete=models.CASCADE, related_name="usage_record")
    provider_code = models.CharField(max_length=48)
    unit_type = models.CharField(max_length=32)
    rate_snapshot = models.JSONField(default=dict)
    usage_state = models.CharField(max_length=24, default="unbilled")
    created_at = models.DateTimeField(auto_now_add=True)


class MessagingTemplateVersion(models.Model):
    """Immutable, tenant-owned messaging snapshot referencing—not copying—Studio assets."""
    class Channel(models.TextChoices):
        SMS = "sms", "SMS"
        RCS = "rcs", "RCS"
        WHATSAPP = "whatsapp", "WhatsApp"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted for review"
        UNDER_REVIEW = "under_review", "Under review"
        APPROVED = "approved", "Approved internally"
        CHANGES_REQUESTED = "changes_requested", "Changes requested"
        REJECTED = "rejected", "Rejected"
        ARCHIVED = "archived", "Archived"

    class ProviderStatus(models.TextChoices):
        NOT_SUBMITTED = "not_submitted", "Not submitted"
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        UNKNOWN = "unknown", "Unknown"
        NOT_APPLICABLE = "not_applicable", "Not applicable"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("platform_identity.Tenant", on_delete=models.CASCADE, related_name="messaging_template_versions")
    source_system = models.CharField(max_length=32)  # e.g. content_studio, video_studio, sms_center, whatsapp
    source_reference = models.CharField(max_length=180)
    version_number = models.PositiveIntegerField(default=1)
    channel = models.CharField(max_length=12, choices=Channel.choices)
    language = models.CharField(max_length=16, default="en")
    content_snapshot = models.JSONField(default=dict)
    variable_schema = models.JSONField(default=list, blank=True)
    media_references = models.JSONField(default=list, blank=True)
    brand_reference = models.CharField(max_length=180, blank=True, default="")
    change_summary = models.CharField(max_length=500, blank=True, default="")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT, db_index=True)
    provider_status = models.CharField(max_length=20, choices=ProviderStatus.choices, default=ProviderStatus.NOT_SUBMITTED)
    provider_reference = models.CharField(max_length=180, blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="messaging_template_versions_created")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="messaging_template_versions_approved")
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "source_system", "source_reference", "channel", "version_number"], name="msg_tpl_version_once")]
        indexes = [models.Index(fields=["tenant", "channel", "status", "updated_at"], name="msg_tpl_tenant_state_idx")]

    def save(self, *args, **kwargs):
        """Approved snapshots are immutable; create the next version for edits."""
        if self.pk:
            original = type(self).objects.filter(pk=self.pk).values("status", "content_snapshot", "variable_schema", "media_references", "channel", "language", "source_reference").first()
            protected = ("content_snapshot", "variable_schema", "media_references", "channel", "language", "source_reference")
            if original and original["status"] == self.Status.APPROVED and any(original[field] != getattr(self, field) for field in protected):
                raise ValidationError("Approved template versions are immutable; create a new version.")
        return super().save(*args, **kwargs)


class MessagingTemplateReview(models.Model):
    class Action(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under review"
        APPROVED = "approved", "Approved"
        CHANGES_REQUESTED = "changes_requested", "Changes requested"
        REJECTED = "rejected", "Rejected"
        ARCHIVED = "archived", "Archived"

    version = models.ForeignKey(MessagingTemplateVersion, on_delete=models.CASCADE, related_name="reviews")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="messaging_template_reviews")
    action = models.CharField(max_length=24, choices=Action.choices)
    comment = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")


class MessagingCampaignDraft(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        VALIDATION_FAILED = "validation_failed", "Validation failed"
        PENDING_APPROVAL = "pending_approval", "Pending approval"
        APPROVED = "approved", "Approved"
        SCHEDULED = "scheduled", "Scheduled"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("platform_identity.Tenant", on_delete=models.CASCADE, related_name="messaging_campaign_drafts")
    name = models.CharField(max_length=180)
    channel = models.CharField(max_length=12, choices=MessagingTemplateVersion.Channel.choices)
    template_version = models.ForeignKey(MessagingTemplateVersion, on_delete=models.PROTECT, related_name="campaign_drafts")
    content_snapshot = models.JSONField(default=dict)
    asset_references = models.JSONField(default=list, blank=True)
    intended_provider = models.CharField(max_length=64, blank=True, default="")
    intended_sender = models.CharField(max_length=120, blank=True, default="")
    schedule_config = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT, db_index=True)
    idempotency_key = models.CharField(max_length=96, db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="messaging_campaign_drafts_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "idempotency_key"], name="msg_campaign_idempotency_once")]
        indexes = [models.Index(fields=["tenant", "channel", "status", "created_at"], name="msg_campaign_tenant_state_idx")]
