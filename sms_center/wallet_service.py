from __future__ import annotations

import hashlib
import json
import logging
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import (
    SMSCreditPackage,
    SMSLog,
    SMSProviderSettings,
    SMSRechargeOrder,
    SMSTemplate,
    SMSWallet,
    SMSWalletTransaction,
)
from wallet.models import WalletTransaction
from wallet.services import (
    credit_wallet,
    debit_wallet,
    refund_wallet,
    get_or_create_central_wallet,
    get_wallet_balance,
    InsufficientWalletBalanceError,
)

logger = logging.getLogger(__name__)

# Configured default SMS rate in paise (25 paise = ₹0.25) per segment based on Starter Pack pricing
DEFAULT_SMS_RATE_PAISE = 25


def get_configured_sms_rate_paise() -> int:
    """
    Returns the configured SMS rate in paise per segment.
    Uses lowest available package rate or standard starter rate (25 paise = ₹0.25).
    """
    pkg = SMSCreditPackage.objects.filter(is_active=True).order_by("sort_order", "id").first()
    if pkg and pkg.credits > 0:
        # e.g., 125.00 INR for 500 credits = 0.25 INR = 25 paise
        rate_paise = int((pkg.base_price / Decimal(pkg.credits) * Decimal(100)).quantize(Decimal("1")))
        return max(1, rate_paise)
    return DEFAULT_SMS_RATE_PAISE


def calculate_sms_segments(message: str) -> Tuple[int, str]:
    """
    Calculate SMS segments and encoding based on standard telecom rules:
    - GSM 7-bit standard: 160 chars for 1 segment, 153 chars per segment for multi-part concatenated SMS.
    - Unicode (UCS-2 / non-GSM): 70 chars for 1 segment, 67 chars per segment for multi-part SMS.
    """
    if not message:
        return 1, "gsm7"

    gsm_basic = (
        "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
        "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ`abcdefghijklmnopqrstuvwxyzäöñüà"
    )
    gsm_extended = "|^€{}[~]\\`"

    is_unicode = False
    gsm_char_count = 0
    for char in message:
        if char in gsm_basic:
            gsm_char_count += 1
        elif char in gsm_extended:
            gsm_char_count += 2
        else:
            is_unicode = True
            break

    if is_unicode:
        encoding = "unicode"
        char_len = len(message)
        if char_len <= 70:
            segments = 1
        else:
            segments = (char_len + 66) // 67
    else:
        encoding = "gsm7"
        if gsm_char_count <= 160:
            segments = 1
        else:
            segments = (gsm_char_count + 152) // 153

    return max(1, segments), encoding


def calculate_sms_charge_paise(message: str) -> Tuple[int, int, str]:
    """
    Returns:
    - segments (int)
    - total_charge_paise (int)
    - encoding (str)
    """
    segments, encoding = calculate_sms_segments(message)
    rate_paise = get_configured_sms_rate_paise()
    total_paise = segments * rate_paise
    return segments, total_paise, encoding


def get_or_create_sms_wallet(user) -> SMSWallet:
    """Authoritative SMS Wallet accessor preserving legacy credit balances."""
    if not user or not user.is_authenticated:
        raise ValueError("Authenticated user required for SMS Wallet")
    wallet, _ = SMSWallet.objects.get_or_create(
        user=user,
        defaults={
            "balance_credits": 0,
            "total_purchased_credits": 0,
            "currency": "INR",
        },
    )
    return wallet


@transaction.atomic
def credit_sms_wallet(
    user,
    credits: int,
    *,
    tx_type: str = SMSWalletTransaction.TxType.RECHARGE,
    reference: str = "",
    idempotency_key: str | None = None,
    description: str = "",
    metadata: dict | None = None,
    created_by=None,
) -> SMSWalletTransaction:
    """Authoritative credit operation ensuring strict idempotency and accurate balances on legacy SMSWallet."""
    if credits <= 0:
        raise ValueError("Credits to add must be strictly positive")

    if idempotency_key:
        existing_txn = SMSWalletTransaction.objects.filter(idempotency_key=idempotency_key).first()
        if existing_txn:
            return existing_txn

    wallet = SMSWallet.objects.select_for_update().get(id=get_or_create_sms_wallet(user).id)

    wallet.balance_credits += credits
    if tx_type == SMSWalletTransaction.TxType.RECHARGE:
        wallet.total_purchased_credits += credits
    elif tx_type == SMSWalletTransaction.TxType.REFUND:
        wallet.total_failed_refunded_credits += credits

    wallet.save(update_fields=[
        "balance_credits",
        "total_purchased_credits",
        "total_failed_refunded_credits",
        "updated_at",
    ])

    txn = SMSWalletTransaction.objects.create(
        wallet=wallet,
        tx_type=tx_type,
        credits=credits,
        balance_after=wallet.balance_credits,
        reference=reference,
        idempotency_key=idempotency_key,
        description=description,
        metadata=metadata or {},
        created_by=created_by,
    )
    return txn


@transaction.atomic
def deduct_sms_credits(
    user,
    credits: int,
    *,
    reference: str = "",
    idempotency_key: str | None = None,
    description: str = "",
    metadata: dict | None = None,
    created_by=None,
    charge_paise: int | None = None,
) -> Tuple[Optional[SMSWalletTransaction], Optional[WalletTransaction]]:
    """
    Authoritative SMS credit & Central Wallet debit operation.
    - If user has legacy SMS credits in SMSWallet, consumes from SMS credits first.
    - If SMS credits are 0 or insufficient, debits Central Wallet in paise.
    - Ensures strict idempotency and prevents double deduction.
    """
    from khatapro.test_safety import require_financial_debit
    require_financial_debit("SMS credit")
    if credits <= 0:
        raise ValueError("Credits to deduct must be strictly positive")

    # If already deducted with this idempotency key, return existing
    if idempotency_key:
        existing_sms_tx = SMSWalletTransaction.objects.filter(idempotency_key=idempotency_key).first()
        existing_central_tx = WalletTransaction.objects.filter(idempotency_key=idempotency_key).first()
        if existing_sms_tx or existing_central_tx:
            return existing_sms_tx, existing_central_tx

    rate_paise = get_configured_sms_rate_paise()
    needed_paise = charge_paise if charge_paise is not None else (credits * rate_paise)

    sms_wallet = SMSWallet.objects.select_for_update().get(id=get_or_create_sms_wallet(user).id)

    # Branch 1: Legacy SMS credits available
    if sms_wallet.balance_credits >= credits:
        sms_wallet.balance_credits -= credits
        sms_wallet.total_consumed_credits += credits
        sms_wallet.save(update_fields=["balance_credits", "total_consumed_credits", "updated_at"])

        sms_tx = SMSWalletTransaction.objects.create(
            wallet=sms_wallet,
            tx_type=SMSWalletTransaction.TxType.CONSUMPTION,
            credits=-credits,
            balance_after=sms_wallet.balance_credits,
            reference=reference,
            idempotency_key=idempotency_key,
            description=description or f"SMS dispatch consumption ({credits} credits)",
            metadata=metadata or {},
            created_by=created_by,
        )
        return sms_tx, None

    # Branch 2: Central Wallet debit (Paise)
    central_idemp = idempotency_key or f"sms_deb_{user.id}_{int(timezone.now().timestamp()*1000)}"
    try:
        central_tx = debit_wallet(
            user=user,
            amount_paise=needed_paise,
            service_code=WalletTransaction.ServiceCode.SMS,
            service_tx_id=reference,
            idempotency_key=central_idemp,
            description=description or f"SMS dispatch ({credits} segments @ {rate_paise}p)",
            metadata=metadata or {},
            created_by=created_by,
        )
    except Exception as exc:
        raise ValueError(f"Insufficient balance for SMS dispatch: {exc}") from exc
    return None, central_tx


@transaction.atomic
def refund_sms_credits(
    log: SMSLog,
    reason: str = "Delivery Failure",
    idempotency_key: str | None = None,
) -> Tuple[Optional[SMSWalletTransaction], Optional[WalletTransaction]]:
    """
    Authoritative failure reimbursement:
    - If Central Wallet was debited, refunds Central Wallet.
    - If legacy SMS credits were consumed, refunds SMSWallet.
    - Strictly prevents double refunds.
    """
    if log.refund_status == "refunded":
        logger.info("SMSLog %s has already been refunded. Skipping.", log.id)
        return None, None

    user = log.user
    if not user:
        log.refund_status = "skipped_no_user"
        log.save(update_fields=["refund_status"])
        return None, None

    refund_key = idempotency_key or f"refund_sms_log_{log.id}"

    sms_refund_tx = None
    central_refund_tx = None

    # Case A: Linked Central Wallet Transaction
    if log.wallet_transaction_id:
        try:
            central_refund_tx = refund_wallet(
                log.wallet_transaction,
                reason=f"{reason} for SMS to {log.masked_mobile}",
                idempotency_key=refund_key,
                created_by=user,
            )
        except Exception as e:
            logger.warning("Central wallet refund skipped or already refunded: %s", e)

    # Case B: Legacy SMS credits consumed
    elif log.credits_deducted > 0:
        sms_refund_tx = credit_sms_wallet(
            user=user,
            credits=log.credits_deducted,
            tx_type=SMSWalletTransaction.TxType.REFUND,
            reference=f"SMS Log #{log.id}",
            idempotency_key=refund_key,
            description=f"{reason} for SMS to {log.masked_mobile}",
            metadata={"log_id": log.id, "mobile": log.mobile, "original_status": log.status},
        )

    log.refund_status = "refunded"
    log.save(update_fields=["refund_status"])
    return sms_refund_tx, central_refund_tx


def create_recharge_order(user, package_id: int, idempotency_key: str | None = None) -> SMSRechargeOrder:
    """Create a pending SMS credit recharge payment order."""
    pkg = SMSCreditPackage.objects.filter(id=package_id, is_active=True).first()
    if not pkg:
        raise ValueError("Selected SMS credit package is invalid or currently inactive.")

    import uuid
    key = idempotency_key or f"sms_order_{user.id}_{pkg.id}_{uuid.uuid4().hex[:12]}"
    existing = SMSRechargeOrder.objects.filter(idempotency_key=key).first()
    if existing:
        return existing

    order_num = f"SMS-{timezone.now():%Y%m%d%H%M%S}-{user.id}-{uuid.uuid4().hex[:4].upper()}"

    order = SMSRechargeOrder.objects.create(
        order_number=order_num,
        user=user,
        package=pkg,
        credits=pkg.credits,
        base_amount=pkg.base_price,
        tax_amount=pkg.tax_amount,
        total_amount=pkg.total_price,
        status=SMSRechargeOrder.Status.PENDING,
        idempotency_key=key,
        metadata={"package_name": pkg.name, "rate_per_sms": str(pkg.rate_per_sms)},
    )
    return order


@transaction.atomic
def settle_recharge_order(
    order: SMSRechargeOrder,
    gateway_payment_id: str,
    *,
    gateway_order_id: str = "",
    gateway_payload: dict | None = None,
) -> Tuple[Optional[SMSWalletTransaction], Optional[WalletTransaction]]:
    """
    Authoritative settlement of an SMS recharge order:
    - Credits Central Wallet in paise (base amount).
    - Preserves SMSRechargeOrder status.
    - Prevents double crediting to SMSWallet and Central Wallet.
    """
    settle_key = f"settle_order_{order.order_number}"

    if order.status == SMSRechargeOrder.Status.SUCCESS:
        existing_central_tx = WalletTransaction.objects.filter(idempotency_key=settle_key).first()
        existing_sms_tx = SMSWalletTransaction.objects.filter(idempotency_key=settle_key).first()
        return existing_sms_tx, existing_central_tx

    order.status = SMSRechargeOrder.Status.SUCCESS
    order.gateway_payment_id = gateway_payment_id
    order.gateway_order_id = gateway_order_id or order.gateway_order_id
    order.settled_at = timezone.now()
    if gateway_payload:
        order.metadata.update({"gateway_payload": gateway_payload})
    order.save(update_fields=[
        "status",
        "gateway_payment_id",
        "gateway_order_id",
        "settled_at",
        "metadata",
        "updated_at",
    ])

    # Convert base amount to paise (e.g. 125.00 INR = 12500 paise)
    base_paise = int(order.base_amount * Decimal(100))

    # Authoritatively credit Central Wallet exactly once
    central_tx = credit_wallet(
        user=order.user,
        amount_paise=base_paise,
        source="sms_package_recharge",
        service_code=WalletTransaction.ServiceCode.SMS,
        reference=order.order_number,
        idempotency_key=settle_key,
        description=f"SMS package recharge: {order.package.name if order.package else ''} (Order #{order.order_number})",
        metadata={
            "order_id": order.id,
            "order_number": order.order_number,
            "credits_included": order.credits,
            "amount_rupees": str(order.total_amount),
            "gateway_payment_id": gateway_payment_id,
        },
        created_by=order.user,
    )
    return None, central_tx
