"""
whatsapp.services.billing
=========================
Authoritative WhatsApp Billing & Central Wallet Ledger Service.

Handles:
1. Wallet Resolution:
   - Identifies the tenant user and binds to their authoritative Central Wallet.
2. Balance Check & Pre-Authorization:
   - Validates available balance in paise against calculated quote.
3. Idempotent Debit:
   - Calls ``wallet.services.debit_wallet()`` with ``service_code='whatsapp'``.
4. Outbound Telemetry Association:
   - Stores the linked ``WalletTransaction``, ``charge_paise``, and ``pricing_snapshot`` on ``WhatsAppMessage``.
5. Single-Refund Enforcement:
   - Automatically reimburses eligible failed/rejected dispatches exactly once via ``wallet.services.refund_wallet()``.
   - Updates ``WhatsAppMessage.refund_status = 'refunded'``.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from django.db import transaction
from django.utils import timezone

from wallet.models import Wallet, WalletTransaction
from wallet.services import debit_wallet, get_or_create_central_wallet, get_wallet_balance, refund_wallet
from whatsapp.models import WhatsAppMessage
from whatsapp.services.pricing import WhatsAppPricingQuote, get_whatsapp_pricing_quote

logger = logging.getLogger(__name__)


class WhatsAppBillingError(Exception):
    """Raised when a WhatsApp billing debit or balance check fails."""


def bill_outbound_whatsapp(
    *,
    owner,
    provider: str,
    message_category: str = "utility",
    message_type: str = "text",
    to: str = "",
    reference: str = "",
    idempotency_key: Optional[str] = None,
    account=None,
    description: str = "",
    metadata: Optional[dict[str, Any]] = None,
) -> tuple[Optional[WalletTransaction], WhatsAppPricingQuote]:
    """
    Evaluates pricing quote and authoritatively debits Central Wallet in paise.
    Returns (wallet_transaction, pricing_quote).
    """
    quote = get_whatsapp_pricing_quote(
        provider=provider,
        message_category=message_category,
        message_type=message_type,
        recipient_phone=to,
        account=account,
    )

    charge_paise = quote.charge_paise
    if charge_paise <= 0:
        # Free dispatch (e.g. self-hosted Web Gateway or promotional zero-rate)
        return None, quote

    # Check Central Wallet balance
    wallet = get_or_create_central_wallet(owner)
    bal_data = get_wallet_balance(owner)
    available_paise = bal_data["balance_paise"]

    if available_paise < charge_paise:
        raise WhatsAppBillingError(
            f"Insufficient Central Wallet balance for WhatsApp dispatch. "
            f"Required: ₹{charge_paise / 100:.2f} ({charge_paise} paise), "
            f"Available: ₹{bal_data['balance_rupees']:.2f}."
        )

    # Idempotent debit
    idemp = idempotency_key or f"wa_deb_{owner.id}_{to}_{int(timezone.now().timestamp() * 1000)}"
    meta = metadata or {}
    meta.update({
        "provider": provider,
        "message_category": message_category,
        "message_type": message_type,
        "recipient": to,
        "pricing_snapshot": quote.to_snapshot(),
    })

    tx_desc = description or f"WhatsApp {quote.message_category} dispatch to {to}"

    central_tx = debit_wallet(
        user=owner,
        amount_paise=charge_paise,
        service_code=WalletTransaction.ServiceCode.WHATSAPP,
        service_tx_id=reference or to,
        idempotency_key=idemp,
        description=tx_desc,
        metadata=meta,
        created_by=owner,
    )

    return central_tx, quote


def refund_whatsapp_message(
    msg: WhatsAppMessage,
    *,
    reason: str = "WhatsApp dispatch failed",
    created_by=None,
) -> Optional[WalletTransaction]:
    """
    Authoritatively refunds the Central Wallet debit for a failed or rejected WhatsAppMessage.
    Enforces double-refund prevention.
    """
    if not msg:
        return None

    if msg.refund_status == "refunded":
        logger.info("WhatsAppMessage #%s has already been refunded. Skipping.", msg.id)
        return None

    if not msg.wallet_transaction:
        msg.refund_status = "ineligible"
        msg.save(update_fields=["refund_status"])
        return None

    if msg.charge_paise <= 0:
        msg.refund_status = "ineligible"
        msg.save(update_fields=["refund_status"])
        return None

    with transaction.atomic():
        # Lock record
        locked_msg = WhatsAppMessage.objects.select_for_update().filter(id=msg.id).first()
        if not locked_msg or locked_msg.refund_status == "refunded":
            return None

        refund_tx = refund_wallet(
            locked_msg.wallet_transaction_id,
            amount_paise=locked_msg.charge_paise,
            reason=reason or f"Outbound WhatsApp to {locked_msg.to_number} failed/rejected",
            created_by=created_by or locked_msg.owner,
        )

        locked_msg.refund_status = "refunded"
        locked_msg.save(update_fields=["refund_status"])

    logger.info("WhatsAppMessage #%s refunded %s paise to Central Wallet.", msg.id, msg.charge_paise)
    return refund_tx
