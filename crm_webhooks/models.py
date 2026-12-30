"""
crm_webhooks/models.py — Phase 10: Enterprise Webhook + API Lead Ingestion Gateway
====================================================================================
Models:
  WebhookEndpoint      — per-company endpoint with HMAC secret + API key + rate limit
  WebhookDelivery      — every inbound webhook attempt (idempotency key, status, retries)
  WebhookDeliveryError — error log per failed delivery
  WebhookReplay        — replay history
"""
from __future__ import annotations

import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def _gen_secret():
    return secrets.token_hex(32)


def _gen_api_key():
    return "wh_" + secrets.token_urlsafe(32)


class WebhookEndpoint(models.Model):
    """
    A registered inbound webhook endpoint for a company.
    Each endpoint gets:
      - A unique slug used in the URL: POST /api/webhooks/receive/{endpoint_key}/
      - HMAC-SHA256 secret for signature verification
      - API key for bearer auth (alternative to HMAC)
    """

    class Source(models.TextChoices):
        FACEBOOK    = "facebook",    "Facebook Lead Ads"
        INSTAGRAM   = "instagram",   "Instagram"
        GOOGLE      = "google",      "Google Ads / Lead Forms"
        LINKEDIN    = "linkedin",    "LinkedIn"
        YOUTUBE     = "youtube",     "YouTube"
        WHATSAPP    = "whatsapp",    "WhatsApp"
        CHATBOT     = "chatbot",     "Chatbot"
        WEBSITE     = "website",     "Website Form"
        ZAPIER      = "zapier",      "Zapier"
        MAKE        = "make",        "Make (Integromat)"
        PABBLY      = "pabbly",      "Pabbly Connect"
        CUSTOM      = "custom",      "Custom / Other"
        ANY         = "any",         "Any / Generic"

    company     = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        related_name="webhook_endpoints",
    )
    created_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
    )

    # Identity
    name         = models.CharField(max_length=200)
    endpoint_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    source       = models.CharField(max_length=30, choices=Source.choices, default=Source.ANY)
    description  = models.TextField(blank=True, default="")
    is_active    = models.BooleanField(default=True, db_index=True)

    # Authentication
    hmac_secret  = models.CharField(max_length=128, default=_gen_secret, editable=False,
                                     help_text="HMAC-SHA256 secret for signature verification")
    api_key      = models.CharField(max_length=100, default=_gen_api_key, unique=True,
                                     help_text="Bearer API key (alternative to HMAC)")
    require_signature = models.BooleanField(default=False,
                                             help_text="Require X-Hub-Signature-256 header")
    require_api_key   = models.BooleanField(default=True,
                                             help_text="Require Authorization: Bearer <api_key>")
    allowed_ips       = models.JSONField(default=list, blank=True,
                                          help_text="Whitelist of allowed source IPs (empty = allow all)")

    # Rate limiting
    rate_limit_per_minute = models.PositiveIntegerField(default=60)

    # Processing
    default_source_tag = models.CharField(max_length=30, blank=True, default="",
                                           help_text="Override lead.source with this value")
    campaign    = models.ForeignKey(
        "marketing.Campaign",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="webhook_endpoints",
        help_text="Auto-link leads from this endpoint to a campaign",
    )
    field_mapping = models.JSONField(default=dict, blank=True,
                                      help_text="Map platform field names → lead field names")

    # Stats
    total_deliveries  = models.PositiveIntegerField(default=0)
    total_leads       = models.PositiveIntegerField(default=0)
    total_duplicates  = models.PositiveIntegerField(default=0)
    total_errors      = models.PositiveIntegerField(default=0)
    last_delivery_at  = models.DateTimeField(null=True, blank=True)

    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        ordering     = ["-created_at"]
        verbose_name = "Webhook Endpoint"

    def __str__(self):
        return f"{self.name} [{self.source}] — {self.company}"

    @property
    def receive_url(self):
        return f"/api/webhooks/receive/{self.endpoint_key}/"

    def rotate_secret(self):
        self.hmac_secret = _gen_secret()
        self.save(update_fields=["hmac_secret", "updated_at"])

    def rotate_api_key(self):
        self.api_key = _gen_api_key()
        self.save(update_fields=["api_key", "updated_at"])


class WebhookDelivery(models.Model):
    """Record of one inbound webhook delivery attempt."""

    class DeliveryStatus(models.TextChoices):
        PENDING   = "pending",   "Pending"
        PROCESSING= "processing","Processing"
        SUCCESS   = "success",   "Success"
        FAILED    = "failed",    "Failed"
        RETRYING  = "retrying",  "Retrying"
        SKIPPED   = "skipped",   "Skipped (duplicate idempotency)"

    endpoint        = models.ForeignKey(WebhookEndpoint, on_delete=models.CASCADE, related_name="deliveries")
    lead            = models.ForeignKey(
        "leads.Lead",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="webhook_deliveries",
    )

    # Idempotency — prevents processing same event twice
    idempotency_key = models.CharField(max_length=200, blank=True, default="", db_index=True,
                                        help_text="Platform event ID for dedup")

    # Request
    raw_payload     = models.JSONField(default=dict, help_text="Original payload as received")
    headers         = models.JSONField(default=dict, blank=True, help_text="Relevant request headers")
    ip_address      = models.GenericIPAddressField(null=True, blank=True)
    signature       = models.CharField(max_length=200, blank=True, default="")

    # Processing
    status          = models.CharField(max_length=20, choices=DeliveryStatus.choices,
                                        default=DeliveryStatus.PENDING, db_index=True)
    attempts        = models.PositiveSmallIntegerField(default=0)
    max_attempts    = models.PositiveSmallIntegerField(default=5)
    next_retry_at   = models.DateTimeField(null=True, blank=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)

    # Result
    lead_created    = models.BooleanField(null=True, blank=True,
                                           help_text="True=new, False=duplicate, None=not processed")
    normalized_payload = models.JSONField(default=dict, blank=True)
    processing_log  = models.JSONField(default=list, blank=True,
                                        help_text="Step-by-step pipeline log")

    created_at      = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["endpoint", "status", "created_at"]),
            models.Index(fields=["endpoint", "idempotency_key"]),
        ]
        verbose_name = "Webhook Delivery"

    def __str__(self):
        return f"Delivery #{self.pk} [{self.status}] — {self.endpoint.name}"

    def log_step(self, step: str, detail: str = ""):
        self.processing_log = list(self.processing_log or [])
        self.processing_log.append({
            "step":   step,
            "detail": detail,
            "at":     timezone.now().isoformat(),
        })


class WebhookDeliveryError(models.Model):
    """Detailed error log for a failed delivery attempt."""

    delivery    = models.ForeignKey(WebhookDelivery, on_delete=models.CASCADE, related_name="errors")
    attempt     = models.PositiveSmallIntegerField(default=1)
    error_type  = models.CharField(max_length=100, blank=True, default="")
    error_message = models.TextField()
    traceback   = models.TextField(blank=True, default="")
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Error attempt #{self.attempt} on Delivery#{self.delivery_id}"


class WebhookReplay(models.Model):
    """Manual replay of a webhook delivery."""

    delivery    = models.ForeignKey(WebhookDelivery, on_delete=models.CASCADE, related_name="replays")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    result_status = models.CharField(max_length=20, blank=True, default="")
    result_detail = models.TextField(blank=True, default="")
    replayed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-replayed_at"]

    def __str__(self):
        return f"Replay of Delivery#{self.delivery_id} at {self.replayed_at}"
