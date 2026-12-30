from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class FinancialOperation(models.Model):
    """Provider-neutral request aggregate. It never executes a provider or posts money."""

    class State(models.TextChoices):
        INITIATED = "initiated", "Initiated"
        VALIDATED = "validated", "Validated"
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        RECONCILIATION_PENDING = "reconciliation_pending", "Reconciliation pending"
        RECONCILED = "reconciled", "Reconciled"
        REFUND_PENDING = "refund_pending", "Refund pending"
        REFUNDED = "refunded", "Refunded"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    tenant = models.ForeignKey("platform_identity.Tenant", on_delete=models.PROTECT, related_name="financial_operations")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="financial_operations")
    operation_type = models.CharField(max_length=48, db_index=True)
    service_code = models.CharField(max_length=48, db_index=True)
    state = models.CharField(max_length=32, choices=State.choices, default=State.INITIATED, db_index=True)
    currency = models.CharField(max_length=3, default="INR")
    requested_amount_paise = models.BigIntegerField(default=0)
    idempotency_key = models.CharField(max_length=96)
    request_fingerprint = models.CharField(max_length=64)
    correlation_id = models.UUIDField(default=uuid.uuid4, db_index=True)
    provider_code = models.CharField(max_length=48, blank=True, default="")
    sanitized_metadata = models.JSONField(default=dict, blank=True)
    parent_operation = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="related_operations")
    wallet_recharge_order = models.ForeignKey("wallet.WalletRechargeOrder", null=True, blank=True, on_delete=models.SET_NULL, related_name="financial_operations")
    payment_transaction = models.ForeignKey("payments.PaymentTransaction", null=True, blank=True, on_delete=models.SET_NULL, related_name="financial_operations")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "service_code", "idempotency_key"], name="finop_tenant_service_idempotency"),
            models.CheckConstraint(condition=models.Q(requested_amount_paise__gte=0), name="finop_nonnegative_amount"),
        ]
        indexes = [models.Index(fields=["tenant", "state", "created_at"]), models.Index(fields=["correlation_id"])]

    def clean(self):
        if self.parent_operation_id and self.parent_operation_id == self.id:
            raise ValidationError("An operation cannot be its own related operation.")


class FinancialOperationEvent(models.Model):
    operation = models.ForeignKey(FinancialOperation, on_delete=models.CASCADE, related_name="events")
    sequence = models.PositiveIntegerField()
    event_type = models.CharField(max_length=48)
    from_state = models.CharField(max_length=32, blank=True, default="")
    to_state = models.CharField(max_length=32, blank=True, default="")
    payload = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [models.UniqueConstraint(fields=["operation", "sequence"], name="finop_event_sequence_once")]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("Financial operation events are immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Financial operation events are immutable.")


class ProviderAttempt(models.Model):
    operation = models.ForeignKey(FinancialOperation, on_delete=models.CASCADE, related_name="provider_attempts")
    attempt_number = models.PositiveIntegerField()
    outcome = models.CharField(max_length=32, default="not_dispatched")
    request_fingerprint = models.CharField(max_length=64)
    response_summary = models.JSONField(default=dict, blank=True)
    latency_ms = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["operation", "attempt_number"], name="finop_attempt_number_once")]


class FinancialOutboxEvent(models.Model):
    operation = models.ForeignKey(FinancialOperation, on_delete=models.CASCADE, related_name="outbox_events")
    topic = models.CharField(max_length=96)
    payload = models.JSONField(default=dict, blank=True)
    idempotency_key = models.CharField(max_length=128, unique=True)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class LedgerPostingLink(models.Model):
    operation = models.OneToOneField(FinancialOperation, on_delete=models.CASCADE, related_name="ledger_posting_link")
    wallet_transaction = models.ForeignKey("wallet.WalletTransaction", null=True, blank=True, on_delete=models.PROTECT, related_name="financial_operation_links")
    posting_status = models.CharField(max_length=24, default="unposted")
    created_at = models.DateTimeField(auto_now_add=True)
