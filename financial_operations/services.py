from __future__ import annotations

import hashlib
import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max

from core.services.business_context import authorize_user_permission
from .models import FinancialOperation, FinancialOperationEvent, FinancialOutboxEvent, ProviderAttempt


class IdempotencyConflict(ValidationError):
    pass


class InvalidStateTransition(ValidationError):
    pass


_TRANSITIONS = {
    FinancialOperation.State.INITIATED: {FinancialOperation.State.VALIDATED, FinancialOperation.State.CANCELLED, FinancialOperation.State.FAILED},
    FinancialOperation.State.VALIDATED: {FinancialOperation.State.PENDING, FinancialOperation.State.CANCELLED, FinancialOperation.State.FAILED},
    FinancialOperation.State.PENDING: {FinancialOperation.State.SUCCESS, FinancialOperation.State.FAILED, FinancialOperation.State.CANCELLED, FinancialOperation.State.RECONCILIATION_PENDING},
    FinancialOperation.State.RECONCILIATION_PENDING: {FinancialOperation.State.RECONCILED, FinancialOperation.State.FAILED},
    FinancialOperation.State.SUCCESS: {FinancialOperation.State.REFUND_PENDING},
    FinancialOperation.State.REFUND_PENDING: {FinancialOperation.State.REFUNDED, FinancialOperation.State.FAILED},
}


def fingerprint(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def ensure_tenant_access(*, actor, tenant, permission="financial_operations.manage") -> None:
    if not actor or not actor.is_authenticated:
        raise PermissionDenied("Authentication required.")
    if getattr(actor, "is_superuser", False) or tenant.owner_id == actor.id:
        return
    allowed, _ = authorize_user_permission(actor, permission, resource=tenant)
    member = tenant.memberships.filter(user=actor, is_active=True).exists()
    if not (allowed and member):
        raise PermissionDenied("Tenant access denied.")


@transaction.atomic
def create_operation(*, tenant, actor, service_code, operation_type, idempotency_key, request_payload, amount_paise=0, provider_code="", **links):
    ensure_tenant_access(actor=actor, tenant=tenant)
    if not idempotency_key:
        raise ValidationError("An idempotency key is required.")
    if amount_paise < 0:
        raise ValidationError("Amount cannot be negative.")
    request_hash = fingerprint(request_payload)
    existing = FinancialOperation.objects.select_for_update().filter(tenant=tenant, service_code=service_code, idempotency_key=idempotency_key).first()
    if existing:
        if existing.request_fingerprint != request_hash:
            raise IdempotencyConflict("Idempotency key is already bound to a different request.")
        return existing, False
    operation = FinancialOperation.objects.create(tenant=tenant, actor=actor, service_code=service_code, operation_type=operation_type, idempotency_key=idempotency_key, request_fingerprint=request_hash, requested_amount_paise=amount_paise, provider_code=provider_code, sanitized_metadata={}, **links)
    FinancialOperationEvent.objects.create(operation=operation, sequence=1, event_type="created", to_state=operation.state, created_by=actor)
    return operation, True


@transaction.atomic
def transition_operation(*, operation_id, actor, to_state, event_type="state_changed", payload=None):
    operation = FinancialOperation.objects.select_for_update().select_related("tenant").get(pk=operation_id)
    ensure_tenant_access(actor=actor, tenant=operation.tenant)
    if to_state not in _TRANSITIONS.get(operation.state, set()):
        raise InvalidStateTransition(f"{operation.state} cannot transition to {to_state}.")
    previous = operation.state
    operation.state = to_state
    operation.save(update_fields=["state", "updated_at"])
    sequence = (operation.events.aggregate(value=Max("sequence"))["value"] or 0) + 1
    FinancialOperationEvent.objects.create(operation=operation, sequence=sequence, event_type=event_type, from_state=previous, to_state=to_state, payload=payload or {}, created_by=actor)
    if to_state in {FinancialOperation.State.SUCCESS, FinancialOperation.State.RECONCILED}:
        FinancialOutboxEvent.objects.get_or_create(operation=operation, topic="financial.operation.confirmed", idempotency_key=f"finop-confirmed:{operation.id}", defaults={"payload": {"operation_id": str(operation.public_id)}})
    return operation


@transaction.atomic
def record_provider_attempt(*, operation_id, actor, request_fingerprint, outcome="not_dispatched", response_summary=None, latency_ms=None):
    operation = FinancialOperation.objects.select_for_update().select_related("tenant").get(pk=operation_id)
    ensure_tenant_access(actor=actor, tenant=operation.tenant)
    number = (operation.provider_attempts.aggregate(value=Max("attempt_number"))["value"] or 0) + 1
    return ProviderAttempt.objects.create(operation=operation, attempt_number=number, request_fingerprint=request_fingerprint, outcome=outcome, response_summary=response_summary or {}, latency_ms=latency_ms)
