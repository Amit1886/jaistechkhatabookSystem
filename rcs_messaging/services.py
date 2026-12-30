from __future__ import annotations

import hashlib
import hmac
import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from core.services.business_context import authorize_user_permission
from .models import RCSAgent, RCSConsent, RCSConversation, RCSMessage, RCSProviderAccount, RCSWebhookReceipt


def recipient_hash(value: str) -> str:
    return hashlib.sha256((value or "").strip().encode()).hexdigest()


def payload_hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def ensure_tenant_access(*, actor, tenant, permission="rcs_messaging.manage"):
    if not actor or not actor.is_authenticated:
        raise PermissionDenied("Authentication required.")
    if getattr(actor, "is_superuser", False) or tenant.owner_id == actor.id:
        return
    allowed, _ = authorize_user_permission(actor, permission, resource=tenant)
    if not (allowed and tenant.memberships.filter(user=actor, is_active=True).exists()):
        raise PermissionDenied("Tenant access denied.")


def validate_rich_payload(payload: dict) -> dict:
    if not isinstance(payload, dict) or payload.get("type") not in {"text", "rich_card", "carousel", "media"}:
        raise ValidationError("Unsupported RCS payload type.")
    message_type = payload["type"]
    if message_type == "text" and not str(payload.get("text") or "").strip():
        raise ValidationError("A text message needs non-empty text.")
    if message_type == "text" and len(str(payload.get("text"))) > 3072:
        raise ValidationError("Text exceeds the supported local draft limit.")
    suggestions = payload.get("suggestions", [])
    if not isinstance(suggestions, list) or len(suggestions) > 11:
        raise ValidationError("At most 11 suggestions are allowed.")
    for suggestion in suggestions:
        if not isinstance(suggestion, dict) or suggestion.get("type") not in {"reply", "open_url", "dial", "view_location", "calendar"}:
            raise ValidationError("Unsupported suggested action.")
        if not suggestion.get("label") or len(str(suggestion["label"])) > 25:
            raise ValidationError("A suggestion label is required and limited to 25 characters.")
        if suggestion["type"] == "open_url" and not str(suggestion.get("url") or "").startswith("https://"):
            raise ValidationError("Open URL actions require an HTTPS URL.")
        if suggestion["type"] == "dial" and not str(suggestion.get("phone_number") or "").lstrip("+").isdigit():
            raise ValidationError("Dial actions require a phone number.")
    if message_type == "media" and not str(payload.get("media") or "").startswith("https://"):
        raise ValidationError("Media drafts require an HTTPS media URL.")
    if message_type == "rich_card" and not any(payload.get(key) for key in ("title", "description", "media")):
        raise ValidationError("A rich card needs title, description, or media.")
    if message_type == "rich_card" and payload.get("media") and not str(payload["media"]).startswith("https://"):
        raise ValidationError("Rich-card media requires an HTTPS URL.")
    if message_type == "carousel":
        cards = payload.get("cards")
        if not isinstance(cards, list) or not 2 <= len(cards) <= 10:
            raise ValidationError("A carousel needs between 2 and 10 cards.")
        for card in cards:
            if not isinstance(card, dict) or not any(card.get(key) for key in ("title", "description", "media")):
                raise ValidationError("Each carousel card needs title, description, or media.")
            if card.get("media") and not str(card["media"]).startswith("https://"):
                raise ValidationError("Carousel media requires an HTTPS URL.")
    return payload


def rich_payload_preview(payload: dict) -> dict:
    """Return a non-sensitive local draft summary; never a provider capability claim."""
    safe = validate_rich_payload(payload)
    return {
        "type": safe["type"],
        "card_count": len(safe.get("cards", [])),
        "suggestion_count": len(safe.get("suggestions", [])),
        "local_only": True,
    }


def can_fallback_to_sms(*, tenant, recipient, purpose):
    rcs = RCSConsent.objects.filter(tenant=tenant, recipient_hash=recipient_hash(recipient), channel=RCSConsent.Channel.RCS, purpose=purpose).first()
    sms = RCSConsent.objects.filter(tenant=tenant, recipient_hash=recipient_hash(recipient), channel=RCSConsent.Channel.SMS, purpose=purpose, opted_in=True, is_stopped=False).first()
    return bool(rcs and not rcs.is_stopped and sms)


@transaction.atomic
def create_outbound_draft(*, actor, tenant, agent, recipient, payload, idempotency_key, purpose="transactional"):
    ensure_tenant_access(actor=actor, tenant=tenant)
    if agent.brand.tenant_id != tenant.id or agent.launch_status != RCSAgent.LaunchStatus.LAUNCHED:
        raise ValidationError("Agent is not approved for live dispatch.")
    consent = RCSConsent.objects.filter(tenant=tenant, recipient_hash=recipient_hash(recipient), channel=RCSConsent.Channel.RCS, purpose=purpose, opted_in=True, is_stopped=False).first()
    if not consent:
        raise PermissionDenied("RCS consent is required.")
    safe_payload = validate_rich_payload(payload)
    conversation, _ = RCSConversation.objects.get_or_create(tenant=tenant, agent=agent, participant_hash=recipient_hash(recipient))
    message, created = RCSMessage.objects.get_or_create(conversation=conversation, idempotency_key=idempotency_key, defaults={"direction": RCSMessage.Direction.OUTBOUND, "status": RCSMessage.Status.VALIDATED, "payload": safe_payload, "payload_hash": payload_hash(safe_payload)})
    if not created and message.payload_hash != payload_hash(safe_payload):
        raise ValidationError("Idempotency key is bound to a different RCS payload.")
    return message, created


@transaction.atomic
def record_verified_webhook(*, provider_account, event_id, body, signature):
    secret = provider_account.webhook_secret or ""
    if not secret:
        raise PermissionDenied("Provider webhook secret is not configured.")
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature or ""):
        raise PermissionDenied("Invalid webhook signature.")
    receipt, created = RCSWebhookReceipt.objects.get_or_create(provider_account=provider_account, provider_event_id=event_id, defaults={"payload_hash": hashlib.sha256(body).hexdigest(), "signature_verified": True})
    return receipt, created
