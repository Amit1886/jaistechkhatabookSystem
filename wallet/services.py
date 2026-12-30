from __future__ import annotations

from decimal import Decimal
import hashlib
import json
import logging
from typing import Any, Dict, Optional, Tuple, Union
import uuid

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.db.models import Sum, Q

from wallet.models import Wallet, WalletTransaction, WalletRechargeOrder, WalletSettings, WithdrawRequest

logger = logging.getLogger(__name__)


class InsufficientWalletBalanceError(Exception):
    """Raised when wallet has insufficient funds for a debit operation."""
    pass


class DuplicateWalletTransactionError(Exception):
    """Raised when an idempotency key conflict occurs."""
    pass


class InvalidWalletOperationError(Exception):
    """Raised when invalid parameters or unauthorized mutations are attempted."""
    pass


def get_or_create_central_wallet(user, currency: str = "INR") -> Wallet:
    """Authoritative accessor for a user/tenant's central wallet."""
    if not user or not user.is_authenticated:
        raise InvalidWalletOperationError("Authenticated user required for Central Wallet.")
    wallet, _ = Wallet.objects.get_or_create(
        user=user,
        defaults={"currency": currency},
    )
    # Ensure settings record exists
    WalletSettings.objects.get_or_create(wallet=wallet, user=user)
    return wallet


def get_wallet_balance(user, currency: str = "INR") -> Dict[str, Any]:
    """Returns authoritative wallet balance in both integer paise and Decimal rupees."""
    wallet = get_or_create_central_wallet(user, currency=currency)
    return {
        "wallet_id": wallet.id,
        "user_id": user.id,
        "balance_paise": wallet.balance_paise,
        "balance_rupees": wallet.balance_rupees,
        "total_credited_paise": wallet.total_credited_paise,
        "total_debited_paise": wallet.total_debited_paise,
        "total_refunded_paise": wallet.total_refunded_paise,
        "currency": wallet.currency,
        "is_low_balance": wallet.is_low_balance,
        "is_active": wallet.is_active,
    }


@transaction.atomic
def credit_wallet(
    user,
    amount_paise: int,
    *,
    source: str = "recharge",
    service_code: str = WalletTransaction.ServiceCode.SYSTEM,
    reference: str = "",
    idempotency_key: str | None = None,
    description: str = "",
    metadata: dict | None = None,
    created_by=None,
) -> WalletTransaction:
    """
    Authoritative credit operation ensuring strict idempotency and accurate ledger balance.
    Always uses integer paise.
    """
    if amount_paise <= 0:
        raise InvalidWalletOperationError("Credit amount must be strictly positive.")

    # Idempotency check: if key already exists, return the existing transaction
    if idempotency_key:
        existing = WalletTransaction.objects.filter(idempotency_key=idempotency_key).first()
        if existing:
            return existing

    # Lock wallet row for update
    wallet = Wallet.objects.select_for_update().get(id=get_or_create_central_wallet(user).id)
    if not wallet.is_active:
        raise InvalidWalletOperationError("Wallet account is inactive or disabled.")

    bal_before = wallet.balance_paise
    bal_after = bal_before + amount_paise

    wallet.balance_paise = bal_after
    wallet.total_credited_paise += amount_paise
    wallet.sync_legacy_balance()
    wallet.save(update_fields=["balance", "balance_paise", "total_credited_paise", "updated_at"])

    tx = WalletTransaction.objects.create(
        wallet=wallet,
        entry_type=WalletTransaction.EntryType.CREDIT,
        amount=Decimal(amount_paise) / Decimal(100),
        amount_paise=amount_paise,
        balance_before_paise=bal_before,
        balance_after_paise=bal_after,
        service_code=service_code,
        source=source,
        reference=reference,
        idempotency_key=idempotency_key,
        status=WalletTransaction.Status.COMPLETED,
        description=description or f"Wallet credited with ₹{Decimal(amount_paise)/Decimal(100):.2f}",
        metadata=metadata or {},
        created_by=created_by,
    )
    return tx


@transaction.atomic
def debit_wallet(
    user,
    amount_paise: int,
    *,
    service_code: str,
    service_tx_id: str = "",
    idempotency_key: str,
    description: str = "",
    metadata: dict | None = None,
    created_by=None,
    allow_negative: bool = False,
) -> WalletTransaction:
    """
    Authoritative debit operation with row-level locking, balance gating, and strict idempotency.
    """
    from khatapro.test_safety import require_financial_debit
    require_financial_debit("central wallet")
    if amount_paise <= 0:
        raise InvalidWalletOperationError("Debit amount must be strictly positive.")

    if not idempotency_key:
        raise InvalidWalletOperationError("Idempotency key is strictly required for wallet debits.")

    # Return existing if replayed
    existing = WalletTransaction.objects.filter(idempotency_key=idempotency_key).first()
    if existing:
        return existing

    wallet = Wallet.objects.select_for_update().get(id=get_or_create_central_wallet(user).id)
    if not wallet.is_active:
        raise InvalidWalletOperationError("Wallet account is inactive or disabled.")

    bal_before = wallet.balance_paise
    if bal_before < amount_paise and not allow_negative:
        raise InsufficientWalletBalanceError(
            f"Insufficient wallet balance. Required: ₹{Decimal(amount_paise)/Decimal(100):.2f}, Available: ₹{wallet.balance_rupees:.2f}"
        )

    bal_after = bal_before - amount_paise
    wallet.balance_paise = bal_after
    wallet.total_debited_paise += amount_paise
    wallet.sync_legacy_balance()
    wallet.save(update_fields=["balance", "balance_paise", "total_debited_paise", "updated_at"])

    tx = WalletTransaction.objects.create(
        wallet=wallet,
        entry_type=WalletTransaction.EntryType.DEBIT,
        amount=Decimal(amount_paise) / Decimal(100),
        amount_paise=amount_paise,
        balance_before_paise=bal_before,
        balance_after_paise=bal_after,
        service_code=service_code,
        service_tx_id=service_tx_id,
        source=f"service:{service_code}",
        reference=service_tx_id,
        idempotency_key=idempotency_key,
        status=WalletTransaction.Status.COMPLETED,
        description=description or f"Usage debit for {service_code}: ₹{Decimal(amount_paise)/Decimal(100):.2f}",
        metadata=metadata or {},
        created_by=created_by,
    )
    return tx


@transaction.atomic
def refund_wallet(
    original_tx: Union[WalletTransaction, int, str],
    *,
    amount_paise: int | None = None,
    reason: str = "",
    idempotency_key: str | None = None,
    created_by=None,
) -> WalletTransaction:
    """
    Authoritative refund for a failed or cancelled service debit.
    Prevents duplicate refunds.
    """
    if isinstance(original_tx, (int, str)):
        tx_obj = WalletTransaction.objects.get(id=original_tx)
    else:
        tx_obj = original_tx

    if tx_obj.entry_type != WalletTransaction.EntryType.DEBIT:
        raise InvalidWalletOperationError("Only DEBIT entries can be refunded.")

    if tx_obj.status == WalletTransaction.Status.REVERSED:
        raise InvalidWalletOperationError("Transaction has already been refunded/reversed.")

    refund_amt = amount_paise if amount_paise is not None else tx_obj.amount_paise
    if refund_amt <= 0 or refund_amt > tx_obj.amount_paise:
        raise InvalidWalletOperationError("Invalid refund amount.")

    idemp = idempotency_key or f"refund:tx_{tx_obj.id}"
    existing = WalletTransaction.objects.filter(idempotency_key=idemp).first()
    if existing:
        return existing

    wallet = Wallet.objects.select_for_update().get(id=tx_obj.wallet_id)
    bal_before = wallet.balance_paise
    bal_after = bal_before + refund_amt

    wallet.balance_paise = bal_after
    wallet.total_refunded_paise += refund_amt
    wallet.sync_legacy_balance()
    wallet.save(update_fields=["balance", "balance_paise", "total_refunded_paise", "updated_at"])

    # Mark original transaction as reversed
    tx_obj.status = WalletTransaction.Status.REVERSED
    tx_obj.save(update_fields=["status"])

    refund_tx = WalletTransaction.objects.create(
        wallet=wallet,
        entry_type=WalletTransaction.EntryType.REFUND,
        amount=Decimal(refund_amt) / Decimal(100),
        amount_paise=refund_amt,
        balance_before_paise=bal_before,
        balance_after_paise=bal_after,
        service_code=tx_obj.service_code,
        service_tx_id=tx_obj.service_tx_id,
        source="refund",
        reference=f"REFUND-TX-{tx_obj.id}",
        idempotency_key=idemp,
        status=WalletTransaction.Status.COMPLETED,
        description=reason or f"Refund for debit transaction #{tx_obj.id}",
        metadata={"original_tx_id": tx_obj.id, "reason": reason},
        created_by=created_by,
    )
    return refund_tx


@transaction.atomic
def reverse_transaction(tx_id: int, *, reason: str, created_by=None) -> WalletTransaction:
    """Administrative reversal for any transaction line."""
    return refund_wallet(tx_id, reason=reason, created_by=created_by)


def create_wallet_recharge_order(
    user,
    amount_rupees: Decimal | int | float,
    *,
    payment_method: str = WalletRechargeOrder.PaymentMethod.UPI,
    gateway_provider: str = "razorpay",
    gateway_order_id: str = "",
) -> WalletRechargeOrder:
    """Creates a pending WalletRechargeOrder with 18% GST calculation in paise."""
    amt_decimal = Decimal(str(amount_rupees))
    if amt_decimal < Decimal("10.00"):
        raise InvalidWalletOperationError("Minimum wallet recharge amount is ₹10.00.")

    base_paise = int(amt_decimal * 100)
    tax_paise = int((Decimal(base_paise) * Decimal("0.18")).quantize(Decimal("1")))
    total_paise = base_paise + tax_paise

    order_num = f"WREC-{timezone.now():%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6].upper()}"
    wallet = get_or_create_central_wallet(user)

    order = WalletRechargeOrder.objects.create(
        order_number=order_num,
        user=user,
        wallet=wallet,
        base_amount_paise=base_paise,
        tax_amount_paise=tax_paise,
        total_amount_paise=total_paise,
        payment_method=payment_method,
        gateway_provider=gateway_provider,
        gateway_order_id=gateway_order_id,
        status=WalletRechargeOrder.Status.PENDING,
    )
    return order


@transaction.atomic
def settle_wallet_recharge_order(
    order: WalletRechargeOrder,
    *,
    gateway_payment_id: str,
    gateway_signature: str = "",
) -> WalletTransaction:
    """
    Authoritative settlement of a recharge order.
    Enforces idempotency and credits wallet exactly once upon verified payment.
    """
    order = WalletRechargeOrder.objects.select_for_update().get(id=order.id)
    idemp_key = f"recharge:order_{order.order_number}"

    if order.status == WalletRechargeOrder.Status.SUCCESS:
        # Already settled, return existing transaction line
        existing = WalletTransaction.objects.filter(idempotency_key=idemp_key).first()
        if existing:
            return existing

    order.gateway_payment_id = gateway_payment_id
    order.gateway_signature = gateway_signature
    order.status = WalletRechargeOrder.Status.SUCCESS
    order.settled_at = timezone.now()
    order.save(update_fields=["gateway_payment_id", "gateway_signature", "status", "settled_at", "updated_at"])

    # Credit base amount to wallet
    tx = credit_wallet(
        user=order.user,
        amount_paise=order.base_amount_paise,
        source="gateway_recharge",
        service_code=WalletTransaction.ServiceCode.RECHARGE,
        reference=order.order_number,
        idempotency_key=idemp_key,
        description=f"Wallet recharge #{order.order_number} via {order.payment_method}",
        metadata={
            "order_number": order.order_number,
            "gateway_provider": order.gateway_provider,
            "gateway_payment_id": gateway_payment_id,
            "tax_paise": order.tax_amount_paise,
            "total_paise": order.total_amount_paise,
        },
        created_by=order.user,
    )
    return tx


def get_service_usage_summary(user, from_date=None, to_date=None) -> Dict[str, Any]:
    """Computes exact aggregated usage broken down by service code."""
    wallet = get_or_create_central_wallet(user)
    qs = WalletTransaction.objects.filter(
        wallet=wallet,
        entry_type=WalletTransaction.EntryType.DEBIT,
        status=WalletTransaction.Status.COMPLETED,
    )
    if from_date:
        qs = qs.filter(created_at__gte=from_date)
    if to_date:
        qs = qs.filter(created_at__lte=to_date)

    breakdown = {}
    total_debit_paise = 0
    for code, label in WalletTransaction.ServiceCode.choices:
        amt = qs.filter(service_code=code).aggregate(total=Sum("amount_paise"))["total"] or 0
        cnt = qs.filter(service_code=code).count()
        breakdown[code] = {
            "label": label,
            "count": cnt,
            "amount_paise": amt,
            "amount_rupees": Decimal(amt) / Decimal(100),
        }
        total_debit_paise += amt

    return {
        "services": breakdown,
        "total_debit_paise": total_debit_paise,
        "total_debit_rupees": Decimal(total_debit_paise) / Decimal(100),
    }


def reconcile_wallet(user) -> Dict[str, Any]:
    """Audit reconciliation comparing wallet cached totals with actual ledger transactions."""
    wallet = get_or_create_central_wallet(user)
    credits_sum = WalletTransaction.objects.filter(
        wallet=wallet,
        entry_type__in=[WalletTransaction.EntryType.CREDIT, WalletTransaction.EntryType.REFUND],
        status=WalletTransaction.Status.COMPLETED,
    ).aggregate(total=Sum("amount_paise"))["total"] or 0

    debits_sum = WalletTransaction.objects.filter(
        wallet=wallet,
        entry_type=WalletTransaction.EntryType.DEBIT,
        status__in=[WalletTransaction.Status.COMPLETED, WalletTransaction.Status.REVERSED],
    ).aggregate(total=Sum("amount_paise"))["total"] or 0

    expected_balance = credits_sum - debits_sum
    discrepancy = wallet.balance_paise - expected_balance

    return {
        "wallet_id": wallet.id,
        "current_balance_paise": wallet.balance_paise,
        "expected_balance_paise": expected_balance,
        "discrepancy_paise": discrepancy,
        "is_reconciled": discrepancy == 0,
    }


# ---------------------------------------------------------------------------
# Legacy Backward Compatibility Wrappers (wallet/services.py old callers)
# ---------------------------------------------------------------------------

def get_or_create_wallet(user) -> Wallet:
    return get_or_create_central_wallet(user)

def credit(user, amount: Decimal, *, source: str = "manual", reference: str = "", metadata=None):
    amount_paise = int(Decimal(str(amount)) * 100)
    credit_wallet(user, amount_paise, source=source, reference=reference, metadata=metadata)
    return get_or_create_central_wallet(user)

def debit(user, amount: Decimal, *, source: str = "manual", reference: str = "", metadata=None):
    amount_paise = int(Decimal(str(amount)) * 100)
    idemp = f"legacy_debit:{uuid.uuid4().hex}"
    debit_wallet(user, amount_paise, service_code=WalletTransaction.ServiceCode.SYSTEM, idempotency_key=idemp, metadata=metadata)
    return get_or_create_central_wallet(user)

def request_withdrawal(user, amount: Decimal, metadata=None) -> WithdrawRequest:
    wallet = get_or_create_central_wallet(user)
    if amount <= 0:
        raise ValueError("Amount must be positive")
    if wallet.balance_rupees < amount:
        raise ValueError("Insufficient wallet balance")
    debit(user, amount, source="withdrawal", reference="withdraw_request")
    return WithdrawRequest.objects.create(wallet=wallet, user=user, amount=amount, metadata=metadata or {})

def approve_withdrawal(request_obj: WithdrawRequest, *, approver, payout_reference: str = ""):
    if request_obj.status != WithdrawRequest.Status.PENDING:
        return request_obj
    request_obj.status = WithdrawRequest.Status.APPROVED
    request_obj.processed_at = timezone.now()
    request_obj.processed_by = approver
    request_obj.payout_reference = payout_reference[:120]
    request_obj.save(update_fields=["status", "processed_at", "processed_by", "payout_reference"])
    return request_obj

def mark_withdrawal_paid(request_obj: WithdrawRequest, *, payout_reference: str = ""):
    request_obj.status = WithdrawRequest.Status.PAID
    request_obj.payout_reference = payout_reference[:120] or request_obj.payout_reference
    request_obj.processed_at = timezone.now()
    request_obj.save(update_fields=["status", "processed_at", "payout_reference"])
    return request_obj
