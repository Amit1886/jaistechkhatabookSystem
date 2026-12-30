from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from commerce.models import Order, OrderItem, Product, PurchaseReturn, Warehouse
from ledger.models import LedgerAccount, LedgerEntry, LedgerTransaction, StockLedger


TWO_PLACES = Decimal("0.01")


def _to_decimal(value) -> Decimal:
    if value is None or value == "":
        return Decimal("0.00")
    if isinstance(value, float):
        raise ValidationError("Floating-point values are not permitted for financial or quantity amounts.")
    try:
        return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    except Exception as exc:
        raise ValidationError(f"Invalid decimal value: {value}") from exc


def _get_or_create_account(owner, name: str, account_type: str, code: str) -> LedgerAccount:
    acc, _ = LedgerAccount.objects.get_or_create(
        owner=owner,
        name=name,
        defaults={
            "account_type": account_type,
            "code": code,
            "is_system": True,
        },
    )
    return acc


def validate_purchase_return(
    *,
    owner,
    party,
    product: Product,
    order: Optional[Order],
    qty: Decimal,
    amount: Decimal,
    exclude_return_id: Optional[int] = None,
) -> None:
    if qty <= Decimal("0.00"):
        raise ValidationError("Return quantity must be greater than 0.00.")
    if amount <= Decimal("0.00"):
        raise ValidationError("Return amount must be greater than 0.00.")
    if party.owner_id != owner.id:
        raise ValidationError("Selected supplier/party does not belong to your account.")
    if product.owner_id != owner.id:
        raise ValidationError("Selected product does not belong to your account.")

    if order is None:
        return

    if order.owner_id != owner.id:
        raise ValidationError("Selected purchase order does not belong to your account.")
    if getattr(order, "status", "").lower() == "cancelled":
        raise ValidationError("Cannot create a Purchase Return against a cancelled order.")
    if order.party_id and order.party_id != party.id:
        raise ValidationError("Selected supplier does not match the purchase order's party.")

    existing_qs = PurchaseReturn.objects.filter(
        owner=owner,
        order=order,
        product=product,
    ).exclude(status__in=["rejected", "cancelled"])
    if exclude_return_id:
        existing_qs = existing_qs.exclude(id=exclude_return_id)

    agg = existing_qs.aggregate(total_qty=Sum("qty"))
    already_qty = agg["total_qty"] or Decimal("0.00")

    ordered_qty = (
        OrderItem.objects.filter(order=order, product=product).aggregate(total=Sum("qty"))["total"]
        or Decimal("0.00")
    )
    if ordered_qty > Decimal("0.00") and already_qty + qty > _to_decimal(ordered_qty):
        raise ValidationError(f"Return quantity ({already_qty + qty}) exceeds purchased quantity ({ordered_qty}).")


@transaction.atomic
def create_purchase_return(
    *,
    owner,
    party,
    product: Product,
    order: Optional[Order] = None,
    qty,
    amount,
    reason: str = "",
) -> PurchaseReturn:
    dec_qty = _to_decimal(qty)
    dec_amount = _to_decimal(amount)
    validate_purchase_return(
        owner=owner,
        party=party,
        product=product,
        order=order,
        qty=dec_qty,
        amount=dec_amount,
    )
    return PurchaseReturn.objects.create(
        owner=owner,
        party=party,
        order=order,
        product=product,
        qty=dec_qty,
        amount=dec_amount,
        reason=(reason or "").strip()[:255],
        status="draft",
    )


@transaction.atomic
def submit_purchase_return(purchase_return: PurchaseReturn, actor) -> PurchaseReturn:
    if purchase_return.owner_id != actor.id:
        raise ValidationError("You do not have permission to submit this Purchase Return.")
    if purchase_return.status != "draft":
        raise ValidationError(f"Only draft Purchase Returns can be submitted (current: {purchase_return.status}).")
    purchase_return.status = "submitted"
    purchase_return.save(update_fields=["status"])
    return purchase_return


@transaction.atomic
def approve_purchase_return(
    purchase_return: PurchaseReturn,
    actor,
    *,
    warehouse: Optional[Warehouse] = None,
) -> tuple[PurchaseReturn, StockLedger, LedgerTransaction]:
    if purchase_return.owner_id != actor.id:
        raise ValidationError("You do not have permission to approve this Purchase Return.")
    if purchase_return.status not in ("draft", "submitted"):
        raise ValidationError(f"Cannot approve Purchase Return in '{purchase_return.status}' status.")

    validate_purchase_return(
        owner=purchase_return.owner,
        party=purchase_return.party,
        product=purchase_return.product,
        order=purchase_return.order,
        qty=purchase_return.qty,
        amount=purchase_return.amount,
        exclude_return_id=purchase_return.id,
    )

    purchase_return.status = "approved"
    purchase_return.save(update_fields=["status"])

    stock_entry = post_purchase_return_stock(purchase_return, warehouse=warehouse)
    gl_txn = post_purchase_return_ledger(purchase_return)
    return purchase_return, stock_entry, gl_txn


@transaction.atomic
def post_purchase_return_stock(purchase_return: PurchaseReturn, warehouse: Optional[Warehouse] = None) -> StockLedger:
    existing = StockLedger.objects.filter(
        owner=purchase_return.owner,
        reference_type="PurchaseReturn",
        reference_id=purchase_return.id,
        reference_line_id=purchase_return.id,
        product=purchase_return.product,
        movement=StockLedger.Movement.OUT,
    ).first()
    if existing:
        return existing

    return StockLedger.objects.create(
        owner=purchase_return.owner,
        date=timezone.now().date(),
        product=purchase_return.product,
        warehouse=warehouse,
        movement=StockLedger.Movement.OUT,
        quantity_in=Decimal("0.00"),
        quantity_out=purchase_return.qty,
        reference_type="PurchaseReturn",
        reference_id=purchase_return.id,
        reference_line_id=purchase_return.id,
    )


@transaction.atomic
def post_purchase_return_ledger(purchase_return: PurchaseReturn) -> LedgerTransaction:
    existing = LedgerTransaction.objects.filter(
        owner=purchase_return.owner,
        voucher_type=LedgerTransaction.VoucherType.DEBIT_NOTE,
        reference_type="PurchaseReturn",
        reference_id=purchase_return.id,
    ).first()
    if existing:
        return existing

    ap_acc = _get_or_create_account(
        purchase_return.owner,
        "Accounts Payable",
        LedgerAccount.AccountType.LIABILITY,
        "2100",
    )
    purchase_return_acc = _get_or_create_account(
        purchase_return.owner,
        "Purchase Returns & Allowances",
        LedgerAccount.AccountType.EXPENSE,
        "5100",
    )

    gl_txn = LedgerTransaction.objects.create(
        owner=purchase_return.owner,
        voucher_type=LedgerTransaction.VoucherType.DEBIT_NOTE,
        date=timezone.now().date(),
        reference_type="PurchaseReturn",
        reference_id=purchase_return.id,
        reference_no=f"PR-{purchase_return.id}",
        narration=f"Purchase Return PR-{purchase_return.id} ({purchase_return.product.name} x {purchase_return.qty}): {purchase_return.reason}".strip(),
        total_debit=purchase_return.amount,
        total_credit=purchase_return.amount,
    )

    LedgerEntry.objects.create(
        transaction=gl_txn,
        account=ap_acc,
        party=purchase_return.party,
        line_no=1,
        description=f"Purchase Return PR-{purchase_return.id} - {purchase_return.party.name}",
        debit=purchase_return.amount,
        credit=Decimal("0.00"),
    )
    LedgerEntry.objects.create(
        transaction=gl_txn,
        account=purchase_return_acc,
        party=None,
        line_no=2,
        description=f"Purchase Return PR-{purchase_return.id} - {purchase_return.product.name}",
        debit=Decimal("0.00"),
        credit=purchase_return.amount,
    )
    return gl_txn


@transaction.atomic
def reject_purchase_return(purchase_return: PurchaseReturn, actor, reason: str = "") -> PurchaseReturn:
    if purchase_return.owner_id != actor.id:
        raise ValidationError("You do not have permission to reject this Purchase Return.")
    if purchase_return.status not in ("draft", "submitted"):
        raise ValidationError(f"Cannot reject Purchase Return in '{purchase_return.status}' status.")
    purchase_return.status = "rejected"
    if reason:
        purchase_return.reason = f"{purchase_return.reason} [Rejected: {reason}]".strip()[:255]
    purchase_return.save(update_fields=["status", "reason"])
    return purchase_return


@transaction.atomic
def cancel_purchase_return(purchase_return: PurchaseReturn, actor, reason: str = "") -> PurchaseReturn:
    if purchase_return.owner_id != actor.id:
        raise ValidationError("You do not have permission to cancel this Purchase Return.")
    if purchase_return.status == "cancelled":
        raise ValidationError("Purchase Return is already cancelled.")

    was_approved = purchase_return.status == "approved"
    purchase_return.status = "cancelled"
    if reason:
        purchase_return.reason = f"{purchase_return.reason} [Cancelled: {reason}]".strip()[:255]
    purchase_return.save(update_fields=["status", "reason"])

    if was_approved:
        orig_stock = StockLedger.objects.filter(
            owner=purchase_return.owner,
            reference_type="PurchaseReturn",
            reference_id=purchase_return.id,
            movement=StockLedger.Movement.OUT,
        ).first()
        if orig_stock and not StockLedger.objects.filter(
            owner=purchase_return.owner,
            reference_type="PurchaseReturnReversal",
            reference_id=purchase_return.id,
            movement=StockLedger.Movement.IN,
        ).exists():
            StockLedger.objects.create(
                owner=purchase_return.owner,
                date=timezone.now().date(),
                product=purchase_return.product,
                warehouse=orig_stock.warehouse,
                movement=StockLedger.Movement.IN,
                quantity_in=orig_stock.quantity_out,
                quantity_out=Decimal("0.00"),
                reference_type="PurchaseReturnReversal",
                reference_id=purchase_return.id,
                reference_line_id=purchase_return.id,
            )

        orig_gl = LedgerTransaction.objects.filter(
            owner=purchase_return.owner,
            voucher_type=LedgerTransaction.VoucherType.DEBIT_NOTE,
            reference_type="PurchaseReturn",
            reference_id=purchase_return.id,
        ).first()
        if orig_gl and not LedgerTransaction.objects.filter(
            owner=purchase_return.owner,
            voucher_type=LedgerTransaction.VoucherType.JOURNAL,
            reference_type="PurchaseReturnReversal",
            reference_id=purchase_return.id,
        ).exists():
            rev_txn = LedgerTransaction.objects.create(
                owner=purchase_return.owner,
                voucher_type=LedgerTransaction.VoucherType.JOURNAL,
                date=timezone.now().date(),
                reference_type="PurchaseReturnReversal",
                reference_id=purchase_return.id,
                reference_no=f"REV-PR-{purchase_return.id}",
                narration=f"Reversal of Purchase Return PR-{purchase_return.id}: {reason}".strip(),
                total_debit=orig_gl.total_credit,
                total_credit=orig_gl.total_debit,
            )
            for idx, entry in enumerate(orig_gl.entries.all().order_by("line_no"), start=1):
                LedgerEntry.objects.create(
                    transaction=rev_txn,
                    account=entry.account,
                    party=entry.party,
                    line_no=idx,
                    description=f"Reversal: {entry.description}",
                    debit=entry.credit,
                    credit=entry.debit,
                )

    return purchase_return
