"""
whatsapp.services.inbound_pipeline
====================================
PHASE 5 — Normalised inbound message pipeline.

Handles every inbound WhatsApp message end-to-end:

  1. Deduplication  (provider_message_id cache + DB check)
  2. Tenant + account mapping
  3. CRM contact find-or-create  (whatsapp.Customer)
  4. STOP/unsubscribe processing
  5. Lead creation  (when configured & permitted)
  6. Bot dispatch   (greeting, away, keyword, menu, human handoff)
  7. Audit logging

Rules:
  - Never creates duplicate Customers or Leads for repeated webhooks.
  - All tenant isolation guaranteed via ``owner`` FK.
  - No hardcoded IDs anywhere.
  - Bot dispatch honours is_enabled, business hours, and cooldown.
"""
from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from typing import Any, Optional

from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

# Cache TTL for deduplication (24 hours)
_DEDUP_TTL = 86_400


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class PipelineResult:
    ok: bool
    action: str = ""          # "deduped", "processed", "bot_reply", "human", "ignored"
    reply: str = ""
    customer_id: Optional[str] = None
    lead_id: Optional[int] = None
    error: str = ""


# ---------------------------------------------------------------------------
# STOP / consent handling
# ---------------------------------------------------------------------------

_STOP_KEYWORDS = {"stop", "unsubscribe", "opt out", "optout", "cancel", "quit", "end", "block"}
_START_KEYWORDS = {"start", "subscribe", "yes", "join"}


def _handle_consent_keywords(*, owner, phone: str, text_lower: str) -> Optional[str]:
    """
    If the message is a STOP/START command, update consent and return a reply.
    Returns None if the message is not a consent command.
    """
    word = text_lower.strip()
    try:
        from whatsapp.models import WhatsAppConsent  # noqa: PLC0415
    except ImportError:
        return None

    if word in _STOP_KEYWORDS:
        WhatsAppConsent.objects.update_or_create(
            owner=owner,
            phone_number=phone,
            defaults={"is_stopped": True, "opted_in": False, "stop_received_at": timezone.now()},
        )
        return "You have been unsubscribed. Reply START to resubscribe."

    if word in _START_KEYWORDS:
        WhatsAppConsent.objects.update_or_create(
            owner=owner,
            phone_number=phone,
            defaults={"is_stopped": False, "opted_in": True, "opted_in_at": timezone.now()},
        )
        return "You have been resubscribed. Welcome back!"

    return None


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

def _dedup_key(account_id, provider_message_id: str) -> str:
    raw = f"wa_dedup:{account_id}:{provider_message_id}"
    return hashlib.sha1(raw.encode()).hexdigest()


def _is_duplicate(account_id, provider_message_id: str) -> bool:
    """
    Returns True if this provider_message_id has been seen before.
    Uses Redis/cache with a 24h window, with DB fallback.
    """
    if not provider_message_id:
        return False

    cache_key = _dedup_key(account_id, provider_message_id)
    if cache.get(cache_key):
        return True

    # DB fallback
    from whatsapp.models import WhatsAppMessage  # noqa: PLC0415
    exists = WhatsAppMessage.objects.filter(
        whatsapp_account_id=account_id,
        provider_message_id=provider_message_id,
    ).exists()
    if exists:
        cache.set(cache_key, 1, _DEDUP_TTL)
        return True

    cache.set(cache_key, 1, _DEDUP_TTL)
    return False


# ---------------------------------------------------------------------------
# CRM contact resolution
# ---------------------------------------------------------------------------

def _find_or_create_customer(*, owner, account, phone: str, display_name: str = ""):
    """
    Find or create a ``whatsapp.Customer`` for this phone number + account.
    Also tries to link to an existing ``khataapp.Party`` by mobile number.
    Never creates duplicates.
    """
    from django.db.models import Q  # noqa: PLC0415
    from whatsapp.models import Customer  # noqa: PLC0415

    phone = (phone or "").strip()
    if not phone:
        return None

    # Try exact match first
    customer = Customer.objects.filter(
        owner=owner, whatsapp_account=account, phone_number=phone
    ).first()
    if customer:
        if display_name and not customer.display_name:
            customer.display_name = display_name
            customer.save(update_fields=["display_name", "updated_at"])
        return customer

    # Try without account (older records)
    customer = Customer.objects.filter(owner=owner, phone_number=phone, whatsapp_account__isnull=True).first()
    if customer:
        # Upgrade: link to account
        customer.whatsapp_account = account
        if display_name and not customer.display_name:
            customer.display_name = display_name
        customer.save(update_fields=["whatsapp_account", "display_name", "updated_at"])
        return customer

    # Resolve party
    party = None
    try:
        from khataapp.models import Party  # noqa: PLC0415
        import re
        digits = re.sub(r"[^0-9]", "", phone)
        d10 = digits[-10:] if len(digits) > 10 else digits
        if d10:
            party = Party.objects.filter(owner=owner).filter(
                Q(whatsapp_number__endswith=d10) | Q(mobile__endswith=d10)
            ).order_by("-id").first()
    except Exception:  # noqa: BLE001
        pass

    customer = Customer.objects.create(
        owner=owner,
        whatsapp_account=account,
        phone_number=phone,
        display_name=(display_name or "").strip(),
        party=party,
    )
    return customer


# ---------------------------------------------------------------------------
# Lead creation
# ---------------------------------------------------------------------------

def _maybe_create_lead(*, owner, customer, account, phone: str, display_name: str, text: str) -> Optional[int]:
    """
    Create a Lead record if:
    - The bot_settings for this account have ``create_lead_on_first_contact=True``
    - No lead already exists for this phone + company
    Returns the lead PK or None.
    """
    try:
        from whatsapp.models import BotSettings  # noqa: PLC0415
        bot_settings = BotSettings.objects.filter(whatsapp_account=account).first()
        if not bot_settings or not bot_settings.create_lead_on_first_contact:
            return None
    except Exception:  # noqa: BLE001
        return None

    try:
        from leads.models import Lead  # noqa: PLC0415
        from core_settings.models import CompanySettings  # noqa: PLC0415

        # Get company if available
        company = None
        try:
            company = CompanySettings.objects.first()
        except Exception:
            company = None

        # Dedup: don't create if a WHATSAPP lead exists for this phone
        existing = Lead.objects.filter(
            whatsapp_number=phone,
            source=Lead.Source.WHATSAPP,
        )
        if company:
            existing = existing.filter(company=company)
        lead_rec = existing.first()
        if lead_rec:
            return lead_rec.pk

        lead = Lead.objects.create(
            company=company,
            created_by=owner,
            source=Lead.Source.WHATSAPP,
            name=display_name or phone,
            mobile=phone,
            whatsapp_number=phone,
            status=Lead.Status.NEW,
            consent=True,
            metadata={
                "first_message": text[:500],
                "whatsapp_account_id": str(account.pk),
            },
        )
        return lead.pk
    except Exception as exc:  # noqa: BLE001
        logger.exception("inbound_pipeline._maybe_create_lead error: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Bot dispatch
# ---------------------------------------------------------------------------

def _dispatch_bot(*, owner, account, customer, text: str, text_lower: str) -> Optional[str]:
    """
    Run the bot engine for this message. Returns a reply string or None if
    no bot reply is appropriate (human handoff, bot disabled, etc.).
    """
    try:
        from whatsapp.models import BotSettings  # noqa: PLC0415
        bot_settings = BotSettings.objects.filter(whatsapp_account=account).first()
        if bot_settings and not bot_settings.bot_enabled:
            return None
    except Exception:
        pass

    # Check greeting cooldown first (don't re-greet within cooldown window)
    # (cooldown stored in cache: "wa_greeted:{owner_id}:{phone}")
    greeted_key = f"wa_greeted:{owner.pk}:{customer.phone_number}"
    is_new_conversation = not cache.get(greeted_key)

    # Run the existing bot engine
    try:
        from whatsapp.services.bot_engine import generate_reply  # noqa: PLC0415
        result = generate_reply(owner=owner, account=account, customer=customer, inbound_text=text)
        if result and result.reply:
            # Mark conversation so we don't re-greet on next message
            cooldown = 3600  # default 1h
            try:
                from whatsapp.models import BotSettings  # noqa: PLC0415
                bs = BotSettings.objects.filter(whatsapp_account=account).first()
                if bs:
                    cooldown = bs.greeting_cooldown_seconds
            except Exception:
                pass
            cache.set(greeted_key, 1, cooldown)
            return result.reply
    except Exception as exc:  # noqa: BLE001
        logger.warning("inbound_pipeline bot_engine error: %s", exc)

    # Fallback: run legacy route_inbound_message
    try:
        from whatsapp.services.message_router import route_inbound_message  # noqa: PLC0415
        result = route_inbound_message(
            owner=owner,
            account=account,
            customer=customer,
            inbound_text=text,
        )
        if result and getattr(result, "reply", ""):
            return result.reply
    except Exception as exc:  # noqa: BLE001
        logger.warning("inbound_pipeline route_inbound_message error: %s", exc)

    return None


# ---------------------------------------------------------------------------
# Public pipeline entry point
# ---------------------------------------------------------------------------

@transaction.atomic
def process_inbound(
    *,
    owner,
    account,
    provider_message_id: str,
    from_number: str,
    to_number: str,
    body: str,
    message_type: str = "text",
    display_name: str = "",
    raw_payload: Optional[dict[str, Any]] = None,
) -> PipelineResult:
    """
    Full inbound processing pipeline. Call this from tasks or webhook handlers.

    This function is idempotent: repeated calls with the same
    ``provider_message_id`` return early without side effects.
    """
    from whatsapp.models import WhatsAppMessage  # noqa: PLC0415

    body = (body or "").strip()
    from_number = (from_number or "").strip()
    to_number = (to_number or "").strip()
    provider_message_id = (provider_message_id or "").strip()

    # 1. Deduplication
    if provider_message_id and _is_duplicate(account.pk, provider_message_id):
        logger.info("inbound_pipeline: duplicate message %s — skipped", provider_message_id)
        return PipelineResult(ok=True, action="deduped")

    # 2. Save raw message record
    msg = WhatsAppMessage.objects.create(
        owner=owner,
        whatsapp_account=account,
        direction=WhatsAppMessage.Direction.INBOUND,
        from_number=from_number,
        to_number=to_number,
        body=body,
        message_type=message_type,
        provider_message_id=provider_message_id,
        raw_payload=raw_payload or {},
        status=WhatsAppMessage.Status.RECEIVED,
    )

    # 3. Consent / STOP keyword check
    text_lower = body.lower()
    consent_reply = _handle_consent_keywords(owner=owner, phone=from_number, text_lower=text_lower)
    if consent_reply:
        msg.parsed_intent = "consent"
        msg.status = WhatsAppMessage.Status.PROCESSED
        msg.save(update_fields=["parsed_intent", "status"])
        # Send the consent reply via messaging_service
        _send_reply(owner=owner, account=account, to=from_number, text=consent_reply)
        return PipelineResult(ok=True, action="consent_reply", reply=consent_reply)

    # 4. CRM contact
    customer = _find_or_create_customer(
        owner=owner, account=account, phone=from_number, display_name=display_name
    )
    if customer:
        msg.customer = customer
        msg.save(update_fields=["customer"])
        try:
            customer.touch_seen()
        except Exception:
            pass

    # 5. Lead creation
    lead_id = _maybe_create_lead(
        owner=owner,
        customer=customer,
        account=account,
        phone=from_number,
        display_name=display_name,
        text=body,
    )

    # 6. Bot dispatch
    reply = _dispatch_bot(
        owner=owner,
        account=account,
        customer=customer,
        text=body,
        text_lower=text_lower,
    )

    msg.status = WhatsAppMessage.Status.PROCESSED
    msg.parsed_intent = "bot_reply" if reply else "human"
    msg.save(update_fields=["status", "parsed_intent"])

    if reply:
        _send_reply(owner=owner, account=account, to=from_number, text=reply)
        return PipelineResult(
            ok=True,
            action="bot_reply",
            reply=reply,
            customer_id=str(customer.pk) if customer else None,
            lead_id=lead_id,
        )

    return PipelineResult(
        ok=True,
        action="human",
        customer_id=str(customer.pk) if customer else None,
        lead_id=lead_id,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _send_reply(*, owner, account, to: str, text: str) -> None:
    """Fire-and-forget reply. Errors are logged, never raised."""
    try:
        from whatsapp.services.messaging_service import send_text  # noqa: PLC0415
        send_text(owner=owner, to=to, text=text, message_category="service", account=account)
    except Exception as exc:  # noqa: BLE001
        logger.exception("inbound_pipeline._send_reply error: %s", exc)
