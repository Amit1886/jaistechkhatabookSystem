"""
Procurement Phase 11B-2 Subphase 2D — Posted Record Immutability Signals.

Protects posted accounting and stock source documents (`PurchaseInvoice`, `PurchaseItem`,
`ThreeWayMatch`, `GoodsReceiptNote`, `GoodsReceiptItem`) against unauthorized direct ORM
mutations or deletions that would leave orphaned `LedgerTransaction` or `StockLedger` entries.

Draft editing remains completely unrestricted.
"""

from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models.signals import pre_delete, pre_save
from django.dispatch import receiver

from ledger.models import LedgerTransaction, StockLedger
from procurement.models import (
    GoodsReceiptItem,
    GoodsReceiptNote,
    PurchaseInvoice,
    PurchaseItem,
    ThreeWayMatch,
)

POSTED_INVOICE_STATUSES = {"posted", "approved"}


def _is_pinv_posted(pinv_id: int | None, status_val: str = "") -> bool:
    if (status_val or "").strip().lower() in POSTED_INVOICE_STATUSES:
        return True
    if not pinv_id:
        return False
    if ThreeWayMatch.objects.filter(supplier_invoice_id=pinv_id, is_posted=True).exists():
        return True
    return LedgerTransaction.objects.filter(
        reference_type="procurement.PurchaseInvoice",
        reference_id=pinv_id,
    ).exists()


def _is_grn_posted(grn: GoodsReceiptNote | None) -> bool:
    if not grn:
        return False
    if bool(grn.is_stock_posted):
        return True
    return StockLedger.objects.filter(
        reference_type="procurement.GoodsReceiptNote",
        reference_id=grn.id,
    ).exists()


def _dec_eq(a, b) -> bool:
    try:
        return Decimal(str(a or "0")) == Decimal(str(b or "0"))
    except Exception:
        return a == b


@receiver(pre_delete, sender=GoodsReceiptNote)
def protect_posted_grn_delete(sender, instance: GoodsReceiptNote, **kwargs):
    if _is_grn_posted(instance):
        raise ValidationError(
            f"Cannot delete Goods Receipt Note {instance.grn_number}: physical stock has already been posted. "
            "Use a debit/return workflow instead."
        )


@receiver(pre_save, sender=GoodsReceiptNote)
def protect_posted_grn_mutation(sender, instance: GoodsReceiptNote, **kwargs):
    if not instance.pk:
        return
    old = (
        GoodsReceiptNote.objects.filter(pk=instance.pk)
        .values("is_stock_posted", "status", "purchase_order_id", "supplier_id", "warehouse_id", "owner_id")
        .first()
    )
    if not old or not old["is_stock_posted"]:
        return

    if not instance.is_stock_posted:
        raise ValidationError(f"Cannot unpost physical stock flag on posted GRN {instance.grn_number}.")
    if (
        old["purchase_order_id"] != instance.purchase_order_id
        or old["supplier_id"] != instance.supplier_id
        or old["warehouse_id"] != instance.warehouse_id
        or old["owner_id"] != instance.owner_id
    ):
        raise ValidationError(f"Cannot alter PO, supplier, warehouse, or owner on posted GRN {instance.grn_number}.")
    if (instance.status or "").lower() in {"draft", "submitted", "inspected", "rejected"}:
        raise ValidationError(f"Cannot revert posted GRN {instance.grn_number} back to '{instance.status}'.")


@receiver(pre_delete, sender=GoodsReceiptItem)
def protect_posted_grn_item_delete(sender, instance: GoodsReceiptItem, **kwargs):
    if getattr(instance, "grn_id", None):
        grn = GoodsReceiptNote.objects.filter(id=instance.grn_id).first()
        if _is_grn_posted(grn):
            raise ValidationError(
                f"Cannot delete GRN item #{instance.id}: parent GRN #{grn.grn_number} stock is already posted."
            )


@receiver(pre_save, sender=GoodsReceiptItem)
def protect_posted_grn_item_mutation(sender, instance: GoodsReceiptItem, **kwargs):
    if not getattr(instance, "grn_id", None):
        return
    grn = GoodsReceiptNote.objects.filter(id=instance.grn_id).first()
    if not _is_grn_posted(grn):
        return

    if not instance.pk:
        raise ValidationError(f"Cannot add line items to stock-posted GRN {grn.grn_number}.")

    old = (
        GoodsReceiptItem.objects.filter(pk=instance.pk)
        .values(
            "product_id",
            "po_item_id",
            "received_quantity",
            "accepted_quantity",
            "rejected_quantity",
            "damaged_quantity",
            "hold_quantity",
            "unit_cost",
        )
        .first()
    )
    if not old:
        return

    if (
        old["product_id"] != instance.product_id
        or old["po_item_id"] != instance.po_item_id
        or not _dec_eq(old["received_quantity"], instance.received_quantity)
        or not _dec_eq(old["accepted_quantity"], instance.accepted_quantity)
        or not _dec_eq(old["rejected_quantity"], instance.rejected_quantity)
        or not _dec_eq(old["damaged_quantity"], instance.damaged_quantity)
        or not _dec_eq(old["hold_quantity"], instance.hold_quantity)
        or not _dec_eq(old["unit_cost"], instance.unit_cost)
    ):
        raise ValidationError(
            f"Cannot modify quantities, unit cost, or product on stock-posted GRN {grn.grn_number}."
        )


@receiver(pre_delete, sender=ThreeWayMatch)
def protect_posted_match_delete(sender, instance: ThreeWayMatch, **kwargs):
    if instance.is_posted or instance.ledger_transaction_id:
        raise ValidationError(
            f"Cannot delete Three-Way Match {instance.match_code}: financial GL voucher is already posted."
        )


@receiver(pre_save, sender=ThreeWayMatch)
def protect_posted_match_mutation(sender, instance: ThreeWayMatch, **kwargs):
    if not instance.pk:
        return
    old = (
        ThreeWayMatch.objects.filter(pk=instance.pk)
        .values(
            "is_posted",
            "ledger_transaction_id",
            "purchase_order_id",
            "goods_receipt_note_id",
            "supplier_invoice_id",
            "supplier_id",
            "status",
            "po_total",
            "grn_landed_total",
            "invoice_total",
            "net_variance",
        )
        .first()
    )
    if not old or not old["is_posted"]:
        return

    if not instance.is_posted:
        raise ValidationError(f"Cannot unpost posted Three-Way Match {instance.match_code}.")
    if (
        old["ledger_transaction_id"] != instance.ledger_transaction_id
        or old["purchase_order_id"] != instance.purchase_order_id
        or old["goods_receipt_note_id"] != instance.goods_receipt_note_id
        or old["supplier_invoice_id"] != instance.supplier_invoice_id
        or old["supplier_id"] != instance.supplier_id
        or old["status"] != instance.status
        or not _dec_eq(old["invoice_total"], instance.invoice_total)
        or not _dec_eq(old["net_variance"], instance.net_variance)
    ):
        raise ValidationError(
            f"Cannot mutate linked documents, status, or totals on posted Three-Way Match {instance.match_code}."
        )


@receiver(pre_delete, sender=PurchaseInvoice)
def protect_posted_purchase_invoice_delete(sender, instance: PurchaseInvoice, **kwargs):
    if _is_pinv_posted(instance.id, instance.status):
        raise ValidationError(
            f"Cannot delete Purchase Invoice #{instance.invoice_number or instance.id}: financial GL is already posted. "
            "Use a Debit Note / Return Note to record adjustments."
        )


@receiver(pre_save, sender=PurchaseInvoice)
def protect_posted_purchase_invoice_mutation(sender, instance: PurchaseInvoice, **kwargs):
    if not instance.pk:
        return
    old = (
        PurchaseInvoice.objects.filter(pk=instance.pk)
        .values("owner_id", "supplier_id", "order_id", "invoice_number", "invoice_date", "invoice_total", "status")
        .first()
    )
    if not old:
        return

    old_posted = _is_pinv_posted(instance.pk, old["status"])
    if not old_posted:
        return

    new_status = (instance.status or "").strip().lower()
    if new_status not in POSTED_INVOICE_STATUSES:
        raise ValidationError(
            f"Cannot revert posted Purchase Invoice #{instance.invoice_number} back to '{instance.status}' status."
        )
    if (
        old["owner_id"] != instance.owner_id
        or old["supplier_id"] != instance.supplier_id
        or old["order_id"] != instance.order_id
        or (old["invoice_number"] or "") != (instance.invoice_number or "")
        or old["invoice_date"] != instance.invoice_date
        or not _dec_eq(old["invoice_total"], instance.invoice_total)
    ):
        raise ValidationError(
            f"Cannot modify financial header fields on posted Purchase Invoice #{instance.invoice_number}. "
            "Issue a Purchase Return / Debit Note for corrections."
        )


@receiver(pre_delete, sender=PurchaseItem)
def protect_posted_purchase_item_delete(sender, instance: PurchaseItem, **kwargs):
    if getattr(instance, "purchase_invoice_id", None):
        inv = PurchaseInvoice.objects.filter(id=instance.purchase_invoice_id).first()
        if inv and _is_pinv_posted(inv.id, inv.status):
            raise ValidationError(
                f"Cannot delete line item #{instance.id}: Purchase Invoice #{inv.invoice_number} is already posted."
            )


@receiver(pre_save, sender=PurchaseItem)
def protect_posted_purchase_item_mutation(sender, instance: PurchaseItem, **kwargs):
    if not getattr(instance, "purchase_invoice_id", None):
        return
    inv = PurchaseInvoice.objects.filter(id=instance.purchase_invoice_id).first()
    if not inv or not _is_pinv_posted(inv.id, inv.status):
        return

    if not instance.pk:
        raise ValidationError(f"Cannot add line items to posted Purchase Invoice #{inv.invoice_number}.")

    old = (
        PurchaseItem.objects.filter(pk=instance.pk)
        .values("product_id", "qty", "rate", "gst_rate", "amount", "unit")
        .first()
    )
    if not old:
        return
    if (
        old["product_id"] != instance.product_id
        or not _dec_eq(old["qty"], instance.qty)
        or not _dec_eq(old["rate"], instance.rate)
        or not _dec_eq(old["gst_rate"], instance.gst_rate)
        or not _dec_eq(old["amount"], instance.amount)
        or (old["unit"] or "") != (instance.unit or "")
    ):
        raise ValidationError(
            f"Cannot modify product, quantity, rate, or tax on posted Purchase Invoice #{inv.invoice_number}."
        )
