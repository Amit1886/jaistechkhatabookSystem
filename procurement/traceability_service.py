"""
Step 12: Invoice-wise Stock Traceability Service.
Traces Supplier -> PO -> GRN -> PurchaseInvoice -> StockLedger -> ProductBatch -> Warehouse -> Sale -> Customer -> Return -> Ledger.
"""
from decimal import Decimal
from typing import Any, Dict, List

from django.shortcuts import get_object_or_404

from commerce.models import OrderItem, Stock
from ledger.models import StockLedger
from procurement.models import GoodsReceiptItem, ProductBatch, ThreeWayMatch


def get_batch_traceability(batch_id: int, owner) -> Dict[str, Any]:
    """
    Build authoritative end-to-end traceability chain for a ProductBatch.
    Never fabricates missing historical links.
    """
    batch = get_object_or_404(
        ProductBatch.objects.select_related(
            "product", "supplier", "warehouse", "grn", "purchase_order"
        ),
        pk=batch_id,
        owner=owner,
    )

    grn = batch.grn
    po = batch.purchase_order or (grn.purchase_order if grn else None)
    supplier = batch.supplier or (grn.supplier if grn else None)

    # Authoritative ThreeWayMatch / PurchaseInvoice links
    matches = []
    invoices = []
    if grn:
        matches = list(
            ThreeWayMatch.objects.filter(owner=owner, goods_receipt_note=grn)
            .select_related("supplier_invoice", "ledger_transaction")
        )
        invoices = [m.supplier_invoice for m in matches if m.supplier_invoice_id]

    # StockLedger movements for this product/warehouse/GRN
    stock_movements = []
    if grn:
        stock_movements = list(
            StockLedger.objects.filter(
                owner=owner,
                product=batch.product,
                reference_type="procurement.GoodsReceiptNote",
                reference_id=grn.id,
            ).order_by("id")
        )

    # Sales items for this product (tenant-isolated)
    sale_items = list(
        OrderItem.objects.filter(
            order__owner=owner,
            order__order_type="SALE",
            product=batch.product,
        )
        .select_related("order", "order__party")
        .order_by("-order__id")[:20]
    )

    sold_qty = sum((Decimal(str(si.qty or 0)) for si in sale_items), Decimal("0.00"))
    received_qty = batch.received_quantity or Decimal("0.00")
    available_qty = batch.available_quantity or Decimal("0.00")

    # Beginner-friendly Hindi/Hinglish summary
    if supplier:
        supplier_line = f"यह माल {supplier.name} से खरीदा गया था।"
    else:
        supplier_line = "Historical batch source unavailable (Supplier link missing)."

    if invoices:
        inv_nums = ", ".join(inv.invoice_number or f"#{inv.id}" for inv in invoices)
        invoice_line = f"यह माल Purchase Invoice {inv_nums} से आया था।"
    else:
        invoice_line = "Historical batch source unavailable (Purchase Invoice link missing)."

    qty_line = (
        f"इस batch में {received_qty} units आए, "
        f"{sold_qty} बिके (product total), और {available_qty} उपलब्ध हैं।"
    )

    return {
        "batch": batch,
        "supplier": supplier,
        "purchase_order": po,
        "grn": grn,
        "matches": matches,
        "invoices": invoices,
        "stock_movements": stock_movements,
        "sale_items": sale_items,
        "hindi_summary": [supplier_line, invoice_line, qty_line],
        "has_historical_gap": not bool(supplier and grn),
    }
