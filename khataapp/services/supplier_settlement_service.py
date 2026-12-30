"""
Step 13: Sales-based Supplier Settlement Service.
Reuses PurchaseInvoice, SupplierPayment, SupplierAdvance, ThreeWayMatch, ProductBatch, and OrderItem.
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional

from django.db.models import Sum
from django.shortcuts import get_object_or_404

from commerce.models import OrderItem
from khataapp.models import Party, SupplierAdvanceAdjustment, SupplierAdvanceRefund, SupplierPayment
from procurement.models import ProductBatch, PurchaseInvoice, ThreeWayMatch

Q2 = Decimal("0.01")
ZERO = Decimal("0.00")


def _q2(val: Any) -> Decimal:
    if val is None:
        return ZERO
    return Decimal(str(val)).quantize(Q2, rounding=ROUND_HALF_UP)


def get_supplier_financial_summary(supplier_id: int, owner) -> Dict[str, Any]:
    """
    Compute authoritative supplier financial summary from POSTED records only.
    Never includes draft/unposted invoices in payable.
    """
    supplier = get_object_or_404(Party, pk=supplier_id, owner=owner, party_type="supplier")

    posted_invoices_total = _q2(
        PurchaseInvoice.objects.filter(
            owner=owner, supplier=supplier, status="posted"
        ).aggregate(t=Sum("invoice_total"))["t"]
    )
    draft_invoices_count = PurchaseInvoice.objects.filter(
        owner=owner, supplier=supplier, status="draft"
    ).count()

    total_payments = _q2(
        SupplierPayment.objects.filter(
            supplier=supplier, status="completed"
        ).aggregate(t=Sum("amount"))["t"]
    )

    advance_adjusted = _q2(
        SupplierAdvanceAdjustment.objects.filter(
            owner=owner, advance_payment__supplier=supplier, status="posted"
        ).aggregate(t=Sum("adjusted_amount"))["t"]
    )
    advance_refunded = _q2(
        SupplierAdvanceRefund.objects.filter(
            owner=owner, advance_payment__supplier=supplier
        ).aggregate(t=Sum("amount"))["t"]
    )
    total_advances = advance_adjusted + advance_refunded
    available_advance = ZERO

    on_hold_count = ThreeWayMatch.objects.filter(
        owner=owner,
        supplier=supplier,
        status__in=[
            "quantity_mismatch",
            "price_mismatch",
            "tax_mismatch",
            "over_invoiced",
            "duplicate_invoice",
        ],
    ).count()

    remaining_payable = max(posted_invoices_total - advance_adjusted - total_payments, ZERO)

    return {
        "supplier": supplier,
        "posted_invoices_total": posted_invoices_total,
        "draft_invoices_count": draft_invoices_count,
        "total_payments": total_payments,
        "total_advances": total_advances,
        "advance_adjusted": advance_adjusted,
        "advance_refunded": advance_refunded,
        "available_advance": available_advance,
        "remaining_payable": remaining_payable,
        "on_hold_count": on_hold_count,
    }


def calculate_sales_based_settlement(
    supplier_id: int,
    owner,
    settlement_rate: Optional[Decimal] = None,
) -> Dict[str, Any]:
    """
    Calculate contractual sales-based settlement for a supplier.
    Excludes unsold stock; never fabricates a settlement percentage if none is provided.
    """
    supplier = get_object_or_404(Party, pk=supplier_id, owner=owner, party_type="supplier")
    batches = list(ProductBatch.objects.filter(owner=owner, supplier=supplier).select_related("product"))

    total_received = sum((_q2(b.received_quantity) for b in batches), ZERO)
    total_unsold = sum((_q2(b.available_quantity) for b in batches), ZERO)
    product_ids = list({b.product_id for b in batches})

    sold_qty = _q2(
        OrderItem.objects.filter(
            order__owner=owner,
            order__order_type="SALE",
            order__status="completed",
            product_id__in=product_ids,
        ).aggregate(t=Sum("qty"))["t"]
    )
    eligible_sold_qty = min(sold_qty, max(total_received - total_unsold, ZERO))

    if settlement_rate is None:
        return {
            "settlement_mode": "STANDARD_PAYABLE_ONLY",
            "contractual_rate_required": True,
            "total_received_qty": total_received,
            "unsold_qty": total_unsold,
            "eligible_sold_qty": eligible_sold_qty,
            "settlement_amount": None,
        }

    rate = _q2(settlement_rate)
    return {
        "settlement_mode": "CONTRACTUAL_SALES_BASED",
        "contractual_rate_required": False,
        "total_received_qty": total_received,
        "unsold_qty": total_unsold,
        "eligible_sold_qty": eligible_sold_qty,
        "settlement_rate": rate,
        "settlement_amount": _q2(eligible_sold_qty * rate),
    }


def get_payment_hold_hindi_banner(purchase_order) -> Optional[Dict[str, str]]:
    """Return beginner-friendly Hindi hold banner if PO has a blocking 3-Way Match."""
    blocking = ThreeWayMatch.objects.filter(
        purchase_order=purchase_order,
        status__in=[
            "quantity_mismatch",
            "price_mismatch",
            "tax_mismatch",
            "over_invoiced",
            "duplicate_invoice",
        ],
    ).first()
    if not blocking:
        return None
    return {
        "title": "यह भुगतान अभी रुका हुआ है।",
        "reason": "कारण: माल और बिल का हिसाब नहीं मिला।",
        "next_step": "अगला काम: discrepancy resolve करके approval लें।",
        "match_code": blocking.match_code,
    }
