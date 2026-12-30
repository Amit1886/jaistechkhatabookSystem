"""
whatsapp.services.messaging_service
====================================
PHASE 5 — Unified tenant-aware outbound messaging service.

ALL outbound WhatsApp messages MUST go through ``send_text``,
``send_template``, or ``send_media`` in this module.

The active provider is resolved at dispatch time — callers never
touch the underlying adapter directly.

Rules:
  - Resolves the active provider via ``WhatsAppAccount.is_active_provider``.
  - Verifies recipient consent before sending promotional messages.
  - Enforces STOP/unsubscribe honouring.
  - Returns a typed ``SendResult`` — never raises on transport errors.
  - Never imports OpenWA or Meta SDK from business-logic views.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from django.conf import settings
from django.utils import timezone

from whatsapp.models import Customer, WhatsAppAccount, WhatsAppMessage
from whatsapp.services.phone import normalize_wa_phone

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SendResult:
    ok: bool
    provider: str
    provider_message_id: str = ""
    status_code: int = 200
    error: str = ""
    response_text: str = ""


# ---------------------------------------------------------------------------
# Consent helpers
# ---------------------------------------------------------------------------

def _has_consent(owner, phone: str, message_category: str = "transactional") -> bool:
    """
    Returns True if the contact has given consent for this message category.

    Categories:
      - ``transactional``  — order, invoice, OTP notifications  (always allowed)
      - ``service``        — replies to customer-initiated messages  (always allowed)
      - ``promotional``    — marketing / campaign  (requires explicit opt-in)

    Consent is stored in ``WhatsAppConsent`` (created in Phase 5 migration).
    Falls back to True for transactional/service when no record exists.
    """
    if message_category in ("transactional", "service", "utility", "authentication"):
        return True  # Always allowed per Meta policy

    # For promotional: require explicit opt-in
    try:
        from whatsapp.models import WhatsAppConsent  # noqa: PLC0415
        consent_obj = WhatsAppConsent.objects.filter(
            owner=owner,
            phone_number=phone,
        ).order_by("-created_at").first()
        if not consent_obj:
            return False
        if consent_obj.is_stopped:
            return False
        return consent_obj.opted_in
    except Exception:
        return False


def _is_stopped(owner, phone: str) -> bool:
    """Returns True if the number has sent STOP / unsubscribed."""
    try:
        from whatsapp.models import WhatsAppConsent  # noqa: PLC0415
        obj = WhatsAppConsent.objects.filter(
            owner=owner,
            phone_number=phone,
            is_stopped=True,
        ).exists()
        return obj
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Active provider resolution
# ---------------------------------------------------------------------------

def get_active_account(owner) -> Optional[WhatsAppAccount]:
    """Return the single active-provider account for this tenant, or None."""
    return (
        WhatsAppAccount.objects.filter(owner=owner, is_active_provider=True, is_active=True)
        .first()
    )


def _get_provider_client(account: WhatsAppAccount):
    """
    Import and return the right low-level client for this account's provider.
    Raises ``RuntimeError`` when the provider is unsupported or unconfigured.
    """
    from whatsapp.services.provider_clients import get_outbound_client  # noqa: PLC0415
    return get_outbound_client(account)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def send_text(
    *,
    owner,
    to: str,
    text: str,
    message_category: str = "transactional",
    account: Optional[WhatsAppAccount] = None,
    log_customer: Optional[Customer] = None,
    idempotency_key: Optional[str] = None,
) -> SendResult:
    """
    Send a plain-text WhatsApp message to ``to`` (E.164 or local number).

    Args:
        owner:              The tenant user.
        to:                 Destination phone number.
        text:               Message body (max 4096 chars for Meta).
        message_category:   ``transactional``, ``service``, or ``promotional``.
        account:            Override the active provider (for internal use / testing).
        log_customer:       Attach to this Customer record in the message log.
        idempotency_key:    Unique billing idempotency key.

    Returns:
        ``SendResult``
    """
    country_code = str(getattr(settings, "WA_DEFAULT_COUNTRY_CODE", "") or "")
    to_norm = normalize_wa_phone(to, default_country_code=country_code)
    if not to_norm:
        return SendResult(ok=False, provider="", error="invalid_phone", status_code=400)

    # Consent gate
    if _is_stopped(owner, to_norm):
        return SendResult(ok=False, provider="", error="recipient_stopped", status_code=403)
    if not _has_consent(owner, to_norm, message_category):
        return SendResult(ok=False, provider="", error="no_consent", status_code=403)

    # Resolve active provider
    active = account or get_active_account(owner)
    if not active:
        return SendResult(ok=False, provider="", error="no_active_provider", status_code=503)

    # Central Wallet Billing: pre-check balance and debit
    from whatsapp.services.billing import bill_outbound_whatsapp, refund_whatsapp_message  # noqa: PLC0415
    central_tx = None
    pricing_quote = None
    try:
        central_tx, pricing_quote = bill_outbound_whatsapp(
            owner=owner,
            provider=active.provider,
            message_category=message_category,
            message_type="text",
            to=to_norm,
            idempotency_key=idempotency_key,
            account=active,
            description=f"WhatsApp text to {to_norm}",
        )
    except Exception as exc:
        logger.warning("Central Wallet billing blocked WhatsApp send_text: %s", exc)
        return SendResult(ok=False, provider=active.provider, error=str(exc), status_code=402)

    try:
        from whatsapp.services import provider_clients  # noqa: PLC0415
        raw = provider_clients.send_text(account=active, to=to_norm, text=text)
        result = SendResult(
            ok=raw.ok,
            provider=active.provider,
            provider_message_id=raw.provider_message_id,
            status_code=raw.status_code,
            response_text=raw.response_text,
            error="" if raw.ok else raw.response_text,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("messaging_service.send_text error: %s", exc)
        result = SendResult(ok=False, provider=active.provider, error=str(exc), status_code=500)

    # Log the outbound message and link Central Wallet transaction
    msg_log = _log_outbound(
        owner=owner,
        account=active,
        customer=log_customer,
        to=to_norm,
        body=text,
        result=result,
        message_type="text",
        central_tx=central_tx,
        pricing_quote=pricing_quote,
    )

    # Reimburse failure immediately if provider dispatch failed
    if not result.ok and msg_log and central_tx:
        refund_whatsapp_message(msg_log, reason=f"Provider dispatch failed: {result.error}")

    return result


def send_template(
    *,
    owner,
    to: str,
    template_name: str,
    language_code: str = "en",
    components: Optional[list[dict[str, Any]]] = None,
    account: Optional[WhatsAppAccount] = None,
    log_customer: Optional[Customer] = None,
    idempotency_key: Optional[str] = None,
) -> SendResult:
    """
    Send an approved Meta template message.
    Only supported when the active provider is ``meta_cloud_api``.
    """
    country_code = str(getattr(settings, "WA_DEFAULT_COUNTRY_CODE", "") or "")
    to_norm = normalize_wa_phone(to, default_country_code=country_code)
    if not to_norm:
        return SendResult(ok=False, provider="", error="invalid_phone", status_code=400)

    if _is_stopped(owner, to_norm):
        return SendResult(ok=False, provider="", error="recipient_stopped", status_code=403)

    active = account or get_active_account(owner)
    if not active:
        return SendResult(ok=False, provider="", error="no_active_provider", status_code=503)

    if active.provider != WhatsAppAccount.Provider.META_CLOUD_API:
        return SendResult(
            ok=False,
            provider=active.provider,
            error="template_not_supported_for_provider",
            status_code=400,
        )

    # Central Wallet Billing for template message
    from whatsapp.services.billing import bill_outbound_whatsapp, refund_whatsapp_message  # noqa: PLC0415
    central_tx = None
    pricing_quote = None
    try:
        central_tx, pricing_quote = bill_outbound_whatsapp(
            owner=owner,
            provider=active.provider,
            message_category="marketing",  # Templates default to marketing or utility
            message_type="template",
            to=to_norm,
            idempotency_key=idempotency_key,
            account=active,
            description=f"WhatsApp template '{template_name}' to {to_norm}",
        )
    except Exception as exc:
        logger.warning("Central Wallet billing blocked WhatsApp send_template: %s", exc)
        return SendResult(ok=False, provider=active.provider, error=str(exc), status_code=402)

    try:
        from whatsapp.providers.meta_cloud import MetaCloudWhatsAppClient  # noqa: PLC0415
        client = MetaCloudWhatsAppClient(
            phone_number_id=active.meta_phone_number_id,
            access_token=active.meta_access_token,
            graph_version=active.meta_graph_version or "v20.0",
        )
        raw = client.send_template(
            to=to_norm,
            template_name=template_name,
            language_code=language_code,
            components=components or [],
        )
        result = SendResult(
            ok=raw.ok,
            provider=active.provider,
            provider_message_id=getattr(raw, "message_id", ""),
            status_code=raw.status_code,
            response_text=raw.response_text,
            error="" if raw.ok else raw.response_text,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("messaging_service.send_template error: %s", exc)
        result = SendResult(ok=False, provider=active.provider, error=str(exc), status_code=500)

    msg_log = _log_outbound(
        owner=owner,
        account=active,
        customer=log_customer,
        to=to_norm,
        body=f"[template:{template_name}]",
        result=result,
        message_type="template",
        central_tx=central_tx,
        pricing_quote=pricing_quote,
    )

    if not result.ok and msg_log and central_tx:
        refund_whatsapp_message(msg_log, reason=f"Template dispatch failed: {result.error}")

    return result


def send_document(
    *,
    owner,
    to: str,
    link: str,
    filename: str = "document.pdf",
    caption: str = "",
    account: Optional[WhatsAppAccount] = None,
    log_customer: Optional[Customer] = None,
    idempotency_key: Optional[str] = None,
) -> SendResult:
    """Send a document (PDF, etc.) by public URL."""
    country_code = str(getattr(settings, "WA_DEFAULT_COUNTRY_CODE", "") or "")
    to_norm = normalize_wa_phone(to, default_country_code=country_code)
    if not to_norm:
        return SendResult(ok=False, provider="", error="invalid_phone", status_code=400)

    if _is_stopped(owner, to_norm):
        return SendResult(ok=False, provider="", error="recipient_stopped", status_code=403)

    active = account or get_active_account(owner)
    if not active:
        return SendResult(ok=False, provider="", error="no_active_provider", status_code=503)

    # Central Wallet Billing for document message
    from whatsapp.services.billing import bill_outbound_whatsapp, refund_whatsapp_message  # noqa: PLC0415
    central_tx = None
    pricing_quote = None
    try:
        central_tx, pricing_quote = bill_outbound_whatsapp(
            owner=owner,
            provider=active.provider,
            message_category="utility",
            message_type="document",
            to=to_norm,
            idempotency_key=idempotency_key,
            account=active,
            description=f"WhatsApp document to {to_norm}",
        )
    except Exception as exc:
        logger.warning("Central Wallet billing blocked WhatsApp send_document: %s", exc)
        return SendResult(ok=False, provider=active.provider, error=str(exc), status_code=402)

    try:
        from whatsapp.services import provider_clients  # noqa: PLC0415
        raw = provider_clients.send_document_link(
            account=active, to=to_norm, link=link, filename=filename, caption=caption
        )
        result = SendResult(
            ok=raw.ok,
            provider=active.provider,
            provider_message_id=getattr(raw, "provider_message_id", ""),
            status_code=raw.status_code,
            response_text=raw.response_text,
            error="" if raw.ok else raw.response_text,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("messaging_service.send_document error: %s", exc)
        result = SendResult(ok=False, provider=active.provider, error=str(exc), status_code=500)

    msg_log = _log_outbound(
        owner=owner,
        account=active,
        customer=log_customer,
        to=to_norm,
        body=f"[document:{filename}]",
        result=result,
        message_type="document",
        central_tx=central_tx,
        pricing_quote=pricing_quote,
    )

    if not result.ok and msg_log and central_tx:
        refund_whatsapp_message(msg_log, reason=f"Document dispatch failed: {result.error}")

    return result


# ---------------------------------------------------------------------------
# Invoice / order notification helpers
# ---------------------------------------------------------------------------

def send_invoice_notification(*, owner, to: str, invoice_pdf_url: str, invoice_number: str, amount: str, customer: Optional[Customer] = None) -> SendResult:
    """Send an invoice PDF notification to a customer."""
    text = f"📄 Invoice #{invoice_number}\nAmount: ₹{amount}\n\nDownload: {invoice_pdf_url}"
    return send_document(
        owner=owner,
        to=to,
        link=invoice_pdf_url,
        filename=f"Invoice_{invoice_number}.pdf",
        caption=f"Invoice #{invoice_number} — ₹{amount}",
        log_customer=customer,
    )


def send_order_notification(*, owner, to: str, order_id, status: str, amount: str, customer: Optional[Customer] = None) -> SendResult:
    """Send an order status update to a customer."""
    text = f"🛒 Order #{order_id} Update\nStatus: {status}\nAmount: ₹{amount}"
    return send_text(
        owner=owner,
        to=to,
        text=text,
        message_category="transactional",
        log_customer=customer,
    )


# ---------------------------------------------------------------------------
# Internal logging
# ---------------------------------------------------------------------------

def _log_outbound(
    *,
    owner,
    account: WhatsAppAccount,
    customer: Optional[Customer],
    to: str,
    body: str,
    result: SendResult,
    message_type: str = "text",
    central_tx=None,
    pricing_quote=None,
) -> Optional[WhatsAppMessage]:
    """Persist an outbound message log entry and link Central Wallet ledger."""
    try:
        charge_paise = pricing_quote.charge_paise if pricing_quote else 0
        snapshot = pricing_quote.to_snapshot() if pricing_quote else {}
        refund_status = "none"
        if not result.ok:
            refund_status = "eligible" if charge_paise > 0 else "none"

        return WhatsAppMessage.objects.create(
            owner=owner,
            whatsapp_account=account,
            customer=customer,
            direction=WhatsAppMessage.Direction.OUTBOUND,
            to_number=to,
            from_number=account.phone_number or "",
            body=body,
            message_type=message_type,
            provider_message_id=result.provider_message_id,
            status=WhatsAppMessage.Status.PROCESSED if result.ok else WhatsAppMessage.Status.FAILED,
            error=result.error,
            wallet_transaction=central_tx,
            charge_paise=charge_paise,
            pricing_snapshot=snapshot,
            refund_status=refund_status,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to persist outbound WhatsAppMessage log: %s", exc)
        return None
