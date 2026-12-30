"""
Step 15: Reports, Universal Search & Offline QR/Barcode Service.
Reuses commerce.Product, khataapp.Party, commerce.Order, procurement.PurchaseInvoice, procurement.ProductBatch.
"""
import base64
import io
import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List

import qrcode
from django.db.models import Q, Sum

from commerce.models import Order, Product
from khataapp.models import Party, SupplierPayment
from procurement.models import ProductBatch, PurchaseInvoice

Q2 = Decimal("0.01")
ZERO = Decimal("0.00")


def _q2(val: Any) -> Decimal:
    if val is None:
        return ZERO
    return Decimal(str(val)).quantize(Q2, rounding=ROUND_HALF_UP)


def universal_search(query: str, owner) -> Dict[str, List[Dict[str, Any]]]:
    """
    Tenant-isolated, permission-safe universal search across Products, Parties, Orders, PurchaseInvoices, and Batches.
    """
    q = (query or "").strip()
    if not q:
        return {"products": [], "parties": [], "orders": [], "purchase_invoices": [], "batches": []}

    products = [
        {"id": p.id, "title": p.name, "code": p.sku, "price": _q2(p.price), "label_hi": "प्रोडक्ट"}
        for p in Product.objects.filter(owner=owner).filter(Q(name__icontains=q) | Q(sku__icontains=q))[:10]
    ]
    parties = [
        {"id": pt.id, "title": pt.name, "type": pt.party_type, "label_hi": "ग्राहक/सप्लायर"}
        for pt in Party.objects.filter(owner=owner).filter(Q(name__icontains=q) | Q(mobile__icontains=q))[:10]
    ]
    orders = [
        {"id": o.id, "title": f"{o.order_type} #{o.id}", "status": o.status, "label_hi": "ऑर्डर"}
        for o in Order.objects.filter(owner=owner).filter(Q(id__icontains=q) | Q(order_type__icontains=q))[:10]
    ]
    purchase_invoices = [
        {"id": inv.id, "title": inv.invoice_number or f"PINV #{inv.id}", "status": inv.status, "label_hi": "सप्लायर बिल"}
        for inv in PurchaseInvoice.objects.filter(owner=owner).filter(invoice_number__icontains=q)[:10]
    ]
    batches = [
        {"id": b.id, "title": b.batch_code, "batch_number": b.batch_number, "label_hi": "बैच/लॉट"}
        for b in ProductBatch.objects.filter(owner=owner).filter(Q(batch_code__icontains=q) | Q(batch_number__icontains=q))[:10]
    ]

    return {
        "products": products,
        "parties": parties,
        "orders": orders,
        "purchase_invoices": purchase_invoices,
        "batches": batches,
    }


def get_step15_financial_summary(owner) -> Dict[str, Any]:
    """Read-only financial summary distinguishing draft vs posted and paid vs pending."""
    posted_purchase = _q2(
        PurchaseInvoice.objects.filter(owner=owner, status="posted").aggregate(t=Sum("invoice_total"))["t"]
    )
    draft_purchase = _q2(
        PurchaseInvoice.objects.filter(owner=owner, status="draft").aggregate(t=Sum("invoice_total"))["t"]
    )
    paid_supplier = _q2(
        SupplierPayment.objects.filter(supplier__owner=owner, status="completed").aggregate(t=Sum("amount"))["t"]
    )
    pending_supplier = _q2(
        SupplierPayment.objects.filter(supplier__owner=owner, status="pending_approval").aggregate(t=Sum("amount"))["t"]
    )
    return {
        "posted_purchase_total": posted_purchase,
        "draft_purchase_total": draft_purchase,
        "paid_supplier_total": paid_supplier,
        "pending_supplier_total": pending_supplier,
    }


def generate_unique_product_sku(product: Product) -> str:
    """Generate a unique SKU/barcode only if missing; never overwrites an existing valid SKU."""
    if product.sku and product.sku.strip():
        return product.sku.strip()
    candidate = f"BLT-{uuid.uuid4().hex[:10].upper()}"
    while Product.objects.filter(sku=candidate).exists():
        candidate = f"BLT-{uuid.uuid4().hex[:10].upper()}"
    product.sku = candidate
    product.save(update_fields=["sku"])
    return candidate


def lookup_product_by_code(code: str, owner):
    """Tenant-isolated barcode/SKU lookup on commerce.Product."""
    c = (code or "").strip()
    if not c:
        return None
    return Product.objects.filter(owner=owner, sku__iexact=c).first()


def render_offline_qr_data_uri(payload: str) -> str:
    """Generate offline QR PNG data URI using local qrcode library (no external qrserver)."""
    img = qrcode.make(payload or "")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"
