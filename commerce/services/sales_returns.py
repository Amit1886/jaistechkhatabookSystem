from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from commerce.models import Invoice, OrderItem, Product, SalesReturn, Warehouse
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


def validate_sales_return(
    *,
    owner,
    party,
    product: Product,
    invoice: Optional[Invoice],
    qty: Decimal,
    amount: Decimal,
    exclude_return_id: Optional[int] = None,
) -> None:
    if qty <= Decimal("0.00"):
        raise ValidationError("Return quantity must be greater than 0.00.")
    if amount <= Decimal("0.00"):
        raise ValidationError("Return amount must be greater than 0.00.")
    if party.owner_id != owner.id:
        raise ValidationError("Selected party does not belong to your account.")
    if product.owner_id != owner.id:
        raise ValidationError("Selected product does not belong to your account.")

    if invoice is None:
        return

    if not invoice.order_id or invoice.order.owner_id != owner.id:
        raise ValidationError("Selected invoice does not belong to your account.")
    if getattr(invoice.order, "status", "").lower() == "cancelled":
        raise ValidationError("Cannot create a Sales Return against a cancelled invoice.")
    if invoice.order.party_id and invoice.order.party_id != party.id:
        raise ValidationError("Selected party does not match the invoice's party.")

    existing_qs = SalesReturn.objects.filter(
        owner=owner,
        invoice=invoice,
        product=product,
    ).exclude(status__in=["rejected", "cancelled"])
    if exclude_return_id:
        existing_qs = existing_qs.exclude(id=exclude_return_id)

    agg = existing_qs.aggregate(total_qty=Sum("qty"), total_amt=Sum("amount"))
    already_qty = agg["total_qty"] or Decimal("0.00")
    already_amt = agg["total_amt"] or Decimal("0.00")

    sold_qty = (
        OrderItem.objects.filter(order=invoice.order, product=product).aggregate(total=Sum("qty"))["total"]
        or Decimal("0.00")
    )
    if sold_qty > Decimal("0.00") and already_qty + qty > _to_decimal(sold_qty):
        raise ValidationError(f"Return quantity ({already_qty + qty}) exceeds sold quantity ({sold_qty}).")

    inv_amt = _to_decimal(invoice.amount)
    if already_amt + amount > inv_amt:
        raise ValidationError(f"Return amount ({already_amt + amount}) exceeds invoice amount ({inv_amt}).")


@transaction.atomic
def create_sales_return(
    *,
    owner,
    party,
    product: Product,
    invoice: Optional[Invoice] = None,
    qty,
    amount,
    reason: str = "",
) -> SalesReturn:
    dec_qty = _to_decimal(qty)
    dec_amount = _to_decimal(amount)
    validate_sales_return(
        owner=owner,
        party=party,
        product=product,
        invoice=invoice,
        qty=dec_qty,
        amount=dec_amount,
    )
    return SalesReturn.objects.create(
        owner=owner,
        party=party,
        invoice=invoice,
        product=product,
        qty=dec_qty,
        amount=dec_amount,
        reason=(reason or "").strip()[:255],
        status="draft",
    )


@transaction.atomic
def submit_sales_return(sales_return: SalesReturn, actor) -> SalesReturn:
    if sales_return.owner_id != actor.id:
        raise ValidationError("You do not have permission to submit this Sales Return.")
    if sales_return.status != "draft":
        raise ValidationError(f"Only draft Sales Returns can be submitted (current: {sales_return.status}).")
    sales_return.status = "submitted"
    sales_return.save(update_fields=["status"])
    return sales_return


@transaction.atomic
def approve_sales_return(
    sales_return: SalesReturn,
    actor,
    *,
    warehouse: Optional[Warehouse] = None,
    condition: str = "saleable",
) -> tuple[SalesReturn, Optional[StockLedger], LedgerTransaction]:
    if sales_return.owner_id != actor.id:
        raise ValidationError("You do not have permission to approve this Sales Return.")
    if sales_return.status not in ("draft", "submitted"):
        raise ValidationError(f"Cannot approve Sales Return in '{sales_return.status}' status.")

    validate_sales_return(
        owner=sales_return.owner,
        party=sales_return.party,
        product=sales_return.product,
        invoice=sales_return.invoice,
        qty=sales_return.qty,
        amount=sales_return.amount,
        exclude_return_id=sales_return.id,
    )

    cond = (condition or "saleable").lower()
    if cond not in ("saleable", "damaged"):
        cond = "saleable"

    sales_return.status = "approved"
    if cond == "damaged" and "[damaged]" not in sales_return.reason.lower():
        sales_return.reason = f"{sales_return.reason} [damaged]".strip()[:255]
    sales_return.save(update_fields=["status", "reason"])

    stock_entry = None
    if cond == "saleable":
        stock_entry = post_sales_return_stock(sales_return, warehouse=warehouse)

    gl_txn = post_sales_return_ledger(sales_return)
    return sales_return, stock_entry, gl_txn


@transaction.atomic
def post_sales_return_stock(sales_return: SalesReturn, warehouse: Optional[Warehouse] = None) -> StockLedger:
    existing = StockLedger.objects.filter(
        owner=sales_return.owner,
        reference_type="SalesReturn",
        reference_id=sales_return.id,
        reference_line_id=sales_return.id,
        product=sales_return.product,
        movement=StockLedger.Movement.IN,
    ).first()
    if existing:
        return existing

    return StockLedger.objects.create(
        owner=sales_return.owner,
        date=timezone.now().date(),
        product=sales_return.product,
        warehouse=warehouse,
        movement=StockLedger.Movement.IN,
        quantity_in=sales_return.qty,
        quantity_out=Decimal("0.00"),
        reference_type="SalesReturn",
        reference_id=sales_return.id,
        reference_line_id=sales_return.id,
    )


@transaction.atomic
def post_sales_return_ledger(sales_return: SalesReturn) -> LedgerTransaction:
    existing = LedgerTransaction.objects.filter(
        owner=sales_return.owner,
        voucher_type=LedgerTransaction.VoucherType.CREDIT_NOTE,
        reference_type="SalesReturn",
        reference_id=sales_return.id,
    ).first()
    if existing:
        return existing

    sales_return_acc = _get_or_create_account(
        sales_return.owner,
        "Sales Returns & Allowances",
        LedgerAccount.AccountType.EXPENSE,
        "4100",
    )
    ar_acc = _get_or_create_account(
        sales_return.owner,
        "Accounts Receivable",
        LedgerAccount.AccountType.ASSET,
        "1200",
    )

    gl_txn = LedgerTransaction.objects.create(
        owner=sales_return.owner,
        voucher_type=LedgerTransaction.VoucherType.CREDIT_NOTE,
        date=timezone.now().date(),
        reference_type="SalesReturn",
        reference_id=sales_return.id,
        reference_no=f"SR-{sales_return.id}",
        narration=f"Sales Return SR-{sales_return.id} ({sales_return.product.name} x {sales_return.qty}): {sales_return.reason}".strip(),
        total_debit=sales_return.amount,
        total_credit=sales_return.amount,
    )

    LedgerEntry.objects.create(
        transaction=gl_txn,
        account=sales_return_acc,
        party=None,
        line_no=1,
        description=f"Sales Return SR-{sales_return.id} - {sales_return.product.name}",
        debit=sales_return.amount,
        credit=Decimal("0.00"),
    )
    LedgerEntry.objects.create(
        transaction=gl_txn,
        account=ar_acc,
        party=sales_return.party,
        line_no=2,
        description=f"Sales Return SR-{sales_return.id} - {sales_return.party.name}",
        debit=Decimal("0.00"),
        credit=sales_return.amount,
    )
    return gl_txn


@transaction.atomic
def reject_sales_return(sales_return: SalesReturn, actor, reason: str = "") -> SalesReturn:
    if sales_return.owner_id != actor.id:
        raise ValidationError("You do not have permission to reject this Sales Return.")
    if sales_return.status not in ("draft", "submitted"):
        raise ValidationError(f"Cannot reject Sales Return in '{sales_return.status}' status.")
    sales_return.status = "rejected"
    if reason:
        sales_return.reason = f"{sales_return.reason} [Rejected: {reason}]".strip()[:255]
    sales_return.save(update_fields=["status", "reason"])
    return sales_return


@transaction.atomic
def cancel_sales_return(sales_return: SalesReturn, actor, reason: str = "") -> SalesReturn:
    if sales_return.owner_id != actor.id:
        raise ValidationError("You do not have permission to cancel this Sales Return.")
    if sales_return.status == "cancelled":
        raise ValidationError("Sales Return is already cancelled.")

    was_approved = sales_return.status == "approved"
    sales_return.status = "cancelled"
    if reason:
        sales_return.reason = f"{sales_return.reason} [Cancelled: {reason}]".strip()[:255]
    sales_return.save(update_fields=["status", "reason"])

    if was_approved:
        orig_stock = StockLedger.objects.filter(
            owner=sales_return.owner,
            reference_type="SalesReturn",
            reference_id=sales_return.id,
            movement=StockLedger.Movement.IN,
        ).first()
        if orig_stock and not StockLedger.objects.filter(
            owner=sales_return.owner,
            reference_type="SalesReturnReversal",
            reference_id=sales_return.id,
            movement=StockLedger.Movement.OUT,
        ).exists():
            StockLedger.objects.create(
                owner=sales_return.owner,
                date=timezone.now().date(),
                product=sales_return.product,
                warehouse=orig_stock.warehouse,
                movement=StockLedger.Movement.OUT,
                quantity_in=Decimal("0.00"),
                quantity_out=orig_stock.quantity_in,
                reference_type="SalesReturnReversal",
                reference_id=sales_return.id,
                reference_line_id=sales_return.id,
            )

        orig_gl = LedgerTransaction.objects.filter(
            owner=sales_return.owner,
            voucher_type=LedgerTransaction.VoucherType.CREDIT_NOTE,
            reference_type="SalesReturn",
            reference_id=sales_return.id,
        ).first()
        if orig_gl and not LedgerTransaction.objects.filter(
            owner=sales_return.owner,
            voucher_type=LedgerTransaction.VoucherType.JOURNAL,
            reference_type="SalesReturnReversal",
            reference_id=sales_return.id,
        ).exists():
            rev_txn = LedgerTransaction.objects.create(
                owner=sales_return.owner,
                voucher_type=LedgerTransaction.VoucherType.JOURNAL,
                date=timezone.now().date(),
                reference_type="SalesReturnReversal",
                reference_id=sales_return.id,
                reference_no=f"REV-SR-{sales_return.id}",
                narration=f"Reversal of Sales Return SR-{sales_return.id}: {reason}".strip(),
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

    return sales_return
