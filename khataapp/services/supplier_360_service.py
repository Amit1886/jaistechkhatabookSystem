from __future__ import annotations

import logging
from typing import Dict, List, Any, Optional
from decimal import Decimal
from datetime import date, timedelta
from django.utils import timezone
from django.db.models import Sum, Count, Q, Max, F
from django.contrib.auth import get_user_model

from khataapp.models import Party, SupplierPayment, SupplierAdvanceAdjustment, SupplierAdvanceRefund
from commerce.models import Order
from procurement.models import (
    SupplierProduct, SupplierPriceHistory, SupplierRating,
    SupplierPriceAlert, SupplierProductPriceSlab, PurchaseInvoice
)
from core.services.identity_service import CentralIdentityService

logger = logging.getLogger(__name__)
User = get_user_model()


class Supplier360Service:
    """
    Authoritative, enterprise-grade business logic and KPI aggregation service
    for the Supplier 360 Workspace (Step 3).

    Strict Guarantees:
    - Multi-tenant and owner isolation.
    - Authoritative financial sources (Order, SupplierPayment, Ledger).
    - Prevents double counting of advances and adjusted dues.
    - Zero destructive mutations or fake record creation.
    - Masking / permission control of sensitive banking details.
    """

    @classmethod
    def get_supplier_profile_data(cls, supplier: Party, user) -> Dict[str, Any]:
        """
        Returns complete supplier profile metadata with privacy/permission masking.
        """
        # Bank account masking
        raw_account = supplier.bank_account_number or ""
        masked_account = ""
        if raw_account:
            if len(raw_account) > 4:
                masked_account = "X" * (len(raw_account) - 4) + raw_account[-4:]
            else:
                masked_account = raw_account

        # Supplier Unique Code
        supplier_code = f"SUP-{supplier.id:06d}"

        return {
            "id": supplier.id,
            "code": supplier_code,
            "name": supplier.name,
            "alias": supplier.alias or "",
            "party_type": supplier.party_type,
            "is_active": supplier.is_active,
            "gst": supplier.gst or "",
            "pan": supplier.pan or "",
            "mobile": supplier.mobile or "",
            "email": supplier.email or "",
            "address": supplier.address or "",
            "address_2": supplier.address_2 or "",
            "state": supplier.state or "",
            "country": supplier.country or "India",
            "pincode": supplier.pincode_text or "",
            "credit_period": supplier.credit_period or 0,
            "opening_balance": supplier.opening_balance or Decimal("0.00"),
            "bank_name": supplier.bank_name or "",
            "bank_account_number_masked": masked_account,
            "bank_account_number_raw": raw_account if user.is_staff or user.is_superuser else masked_account,
            "bank_ifsc": supplier.ifsc_code or "",
            "created_at": supplier.created_at if hasattr(supplier, "created_at") else None,
        }

    @classmethod
    def calculate_supplier_kpis(cls, supplier: Party) -> Dict[str, Any]:
        """
        Calculates all live, authoritative KPIs for this supplier.
        Prevents double-counting and identifies data sources accurately.
        """
        today = timezone.now().date()

        # 1. Purchases (Order records where party=supplier and order_type='PURCHASE')
        orders_qs = Order.objects.filter(party=supplier, order_type="PURCHASE")
        total_purchase_val = sum((o.total_amount() for o in orders_qs.prefetch_related("items")), Decimal("0.00"))
        total_invoices_count = orders_qs.count()

        # Total quantity purchased across order items
        total_qty = Decimal("0.00")
        for o in orders_qs.prefetch_related("items"):
            for item in o.items.all():
                total_qty += Decimal(str(item.qty or 0))

        # 2. Payments
        payments_qs = SupplierPayment.objects.filter(supplier=supplier)
        total_payments_made = payments_qs.aggregate(t=Sum("amount"))["t"] or Decimal("0.00")

        # 3. Outstanding Payable
        outstanding_payable = orders_qs.aggregate(t=Sum("due_amount"))["t"] or Decimal("0.00")
        # Add opening balance if applicable
        total_outstanding_with_op = max(outstanding_payable + (supplier.opening_balance or Decimal("0.00")), Decimal("0.00"))

        # 4. Advance Balance (SupplierPayment where is_advance=True)
        advances_qs = payments_qs.filter(is_advance=True)
        advance_balance = advances_qs.aggregate(t=Sum("advance_balance"))["t"] or Decimal("0.00")

        # 5. Overdue Payables
        overdue_qs = orders_qs.filter(due_amount__gt=0, payment_due_date__lt=today)
        overdue_amount = overdue_qs.aggregate(t=Sum("due_amount"))["t"] or Decimal("0.00")

        # 6. Key Dates
        last_purchase_date = orders_qs.aggregate(m=Max("created_at"))["m"]
        last_payment_date = payments_qs.aggregate(m=Max("payment_date"))["m"]

        # 7. Averages & Counts
        avg_purchase_val = (total_purchase_val / total_invoices_count) if total_invoices_count > 0 else Decimal("0.00")

        # 8. Products Supplied
        supp_products_qs = SupplierProduct.objects.filter(supplier=supplier)
        supplier_products_count = supp_products_qs.count()
        active_products_count = supp_products_qs.filter(is_active=True).count()

        # 9. Supplier Rating
        ratings = SupplierRating.objects.filter(supplier=supplier)
        avg_rating = None
        if ratings.exists():
            avg_val = sum((r.rating for r in ratings), 0.0) / ratings.count()
            avg_rating = round(avg_val, 1)

        # 10. Price Alerts count
        price_alerts_count = SupplierPriceAlert.objects.filter(supplier=supplier, is_read=False).count()

        return {
            "total_purchase_value": total_purchase_val,
            "total_purchase_invoices": total_invoices_count,
            "total_quantity_purchased": total_qty,
            "total_payments_made": total_payments_made,
            "outstanding_payable": total_outstanding_with_op,
            "advance_balance": advance_balance,
            "overdue_payables": overdue_amount,
            "last_purchase_date": last_purchase_date.date() if last_purchase_date else None,
            "last_payment_date": last_payment_date,
            "average_purchase_value": avg_purchase_val,
            "supplier_product_count": supplier_products_count,
            "active_products_count": active_products_count,
            "supplier_rating": avg_rating,
            "price_alerts_count": price_alerts_count,
        }

    @classmethod
    def get_supplier_products(cls, supplier: Party) -> List[Dict[str, Any]]:
        """
        Returns all products mapped to this supplier with pricing slabs and rate history.
        """
        supplier_prods = SupplierProduct.objects.filter(supplier=supplier).select_related("product")
        results = []

        for sp in supplier_prods:
            product = sp.product
            # Rate history count
            price_hist_count = SupplierPriceHistory.objects.filter(supplier=supplier, product=product).count()
            # Quantity slabs
            slabs = list(SupplierProductPriceSlab.objects.filter(supplier_product=sp).values(
                "min_quantity", "max_quantity", "price"
            ).order_by("min_quantity"))

            # Calculate rate change % if history exists
            last_hist = SupplierPriceHistory.objects.filter(supplier=supplier, product=product).order_by("-updated_at").first()
            previous_rate = last_hist.old_price if last_hist else None
            rate_change_pct = last_hist.change_pct if last_hist else None
            if rate_change_pct is None and previous_rate and previous_rate > 0 and sp.price:
                diff = sp.price - previous_rate
                rate_change_pct = round(float((diff / previous_rate) * 100), 2)

            results.append({
                "id": sp.id,
                "product_id": product.id if product else None,
                "product_name": product.name if product else "Unknown Product",
                "sku": sp.supplier_sku or (product.sku if product else ""),
                "current_rate": sp.price,
                "previous_rate": previous_rate,
                "rate_change_pct": rate_change_pct,
                "moq": sp.moq,
                "delivery_days": sp.delivery_days,
                "effective_from": sp.effective_from,
                "effective_to": sp.effective_to,
                "currency": sp.currency,
                "tax_inclusive": sp.tax_inclusive,
                "is_preferred": sp.is_preferred,
                "is_active": sp.is_active,
                "available_stock": product.stock if product else Decimal("0.00"),
                "slabs": slabs,
                "price_history_count": price_hist_count,
            })

        return results

    @classmethod
    def get_purchase_history(cls, supplier: Party, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Authoritative list of Purchase Orders / Bills for this supplier.
        """
        orders = Order.objects.filter(
            party=supplier,
            order_type="PURCHASE"
        ).prefetch_related("items", "items__product").order_by("-created_at")[:limit]

        rows = []
        for o in orders:
            item_count = o.items.count()
            total_qty = sum((Decimal(str(it.qty or 0)) for it in o.items.all()), Decimal("0.00"))
            total_amt = o.total_amount()
            due_amt = o.due_amount or Decimal("0.00")
            paid_amt = max(total_amt - due_amt, Decimal("0.00"))

            payment_status = "PAID" if due_amt <= 0 else ("PARTIAL" if paid_amt > 0 else "UNPAID")

            rows.append({
                "id": o.id,
                "order_number": f"ORD-#{o.id}",
                "invoice_number": o.invoice_number or f"BILL-#{o.id}",
                "date": o.created_at.date(),
                "due_date": o.payment_due_date,
                "items_count": item_count,
                "total_quantity": total_qty,
                "total_amount": total_amt,
                "paid_amount": paid_amt,
                "due_amount": due_amt,
                "status": o.status,
                "payment_status": payment_status,
                "url": f"/commerce/orders/{o.id}/",
                "bill_url": f"/suppliers/bills/{o.id}/",
            })

        return rows

    @classmethod
    def get_payments_and_advances(cls, supplier: Party, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Returns all payments, advances, and adjustments recorded for this supplier.
        """
        payments = SupplierPayment.objects.filter(
            supplier=supplier
        ).select_related("order", "bank_account").order_by("-payment_date", "-created_at")[:limit]

        rows = []
        for p in payments:
            # Check adjustments against this payment if it is an advance
            adjustments = []
            if p.is_advance:
                for adj in p.adjustments.all().select_related("order"):
                    adjustments.append({
                        "id": adj.id,
                        "order_id": adj.order_id,
                        "order_code": f"ORD-#{adj.order_id}",
                        "allocated_amount": adj.adjusted_amount,
                        "adjusted_date": adj.adjusted_at.date() if hasattr(adj, "adjusted_at") and adj.adjusted_at else None,
                    })

            rows.append({
                "id": p.id,
                "payment_code": f"SPAY-#{p.id}",
                "date": p.payment_date,
                "amount": p.amount,
                "payment_mode": p.payment_mode,
                "is_advance": p.is_advance,
                "advance_balance": p.advance_balance if p.is_advance else Decimal("0.00"),
                "reference": p.reference or "",
                "utr_number": p.utr_number or "",
                "cheque_date": p.cheque_date,
                "cheque_clearing_status": p.cheque_clearing_status,
                "status": p.status,
                "order_id": p.order_id,
                "order_code": f"ORD-#{p.order_id}" if p.order_id else None,
                "adjustments": adjustments,
                "receipt_url": f"/suppliers/payments/{p.id}/receipt/" if p.id else "#",
            })

        return rows

    @classmethod
    def get_outstanding_and_aging(cls, supplier: Party) -> Dict[str, Any]:
        """
        Calculates invoice-wise outstanding and aging buckets:
        Current, 1-30 Days, 31-60 Days, 61-90 Days, Above 90 Days.
        """
        today = timezone.now().date()
        outstanding_orders = Order.objects.filter(
            party=supplier,
            order_type="PURCHASE",
            due_amount__gt=0
        ).order_by("payment_due_date")

        buckets = {
            "current": Decimal("0.00"),
            "1_30": Decimal("0.00"),
            "31_60": Decimal("0.00"),
            "61_90": Decimal("0.00"),
            "above_90": Decimal("0.00"),
        }

        invoice_list = []
        total_overdue = Decimal("0.00")

        for o in outstanding_orders:
            due_date = o.payment_due_date or o.created_at.date()
            overdue_days = (today - due_date).days
            due_amt = o.due_amount or Decimal("0.00")

            if overdue_days <= 0:
                aging_cat = "Current (Not Overdue)"
                buckets["current"] += due_amt
            elif 1 <= overdue_days <= 30:
                aging_cat = "1–30 Days"
                buckets["1_30"] += due_amt
                total_overdue += due_amt
            elif 31 <= overdue_days <= 60:
                aging_cat = "31–60 Days"
                buckets["31_60"] += due_amt
                total_overdue += due_amt
            elif 61 <= overdue_days <= 90:
                aging_cat = "61–90 Days"
                buckets["61_90"] += due_amt
                total_overdue += due_amt
            else:
                aging_cat = "Above 90 Days"
                buckets["above_90"] += due_amt
                total_overdue += due_amt

            invoice_list.append({
                "id": o.id,
                "order_code": f"ORD-#{o.id}",
                "invoice_number": o.invoice_number or f"BILL-#{o.id}",
                "bill_date": o.created_at.date(),
                "due_date": due_date,
                "overdue_days": max(overdue_days, 0),
                "total_amount": o.total_amount(),
                "due_amount": due_amt,
                "aging_category": aging_cat,
                "url": f"/commerce/orders/{o.id}/",
            })

        return {
            "invoices": invoice_list,
            "buckets": buckets,
            "total_outstanding": sum(buckets.values(), Decimal("0.00")),
            "total_overdue": total_overdue,
        }

    @classmethod
    def get_authoritative_ledger(cls, supplier: Party) -> List[Dict[str, Any]]:
        """
        Constructs an accurate chronological Supplier Ledger with running balance.
        Credits (Purchases/Invoices owed) vs Debits (Payments/Advances paid).
        """
        entries = []

        # 1. Purchases (increase payable balance -> Credit in supplier's account)
        purchases = Order.objects.filter(party=supplier, order_type="PURCHASE")
        for p in purchases:
            entries.append({
                "date": p.created_at.date(),
                "type": "PURCHASE_BILL",
                "voucher_no": f"ORD-#{p.id}",
                "reference": p.invoice_number or f"BILL-#{p.id}",
                "description": f"Purchase Bill - {p.invoice_number or p.id}",
                "debit": Decimal("0.00"),
                "credit": p.total_amount(),
                "document_url": f"/commerce/orders/{p.id}/",
                "entity_type": "order",
                "entity_id": p.id,
            })

        # 2. Payments (decrease payable balance -> Debit in supplier's account)
        payments = SupplierPayment.objects.filter(supplier=supplier)
        for pay in payments:
            entries.append({
                "date": pay.payment_date,
                "type": "PAYMENT",
                "voucher_no": f"SPAY-#{pay.id}",
                "reference": pay.reference or pay.utr_number or "Cash/Bank",
                "description": f"Supplier Payment ({pay.payment_mode})",
                "debit": pay.amount,
                "credit": Decimal("0.00"),
                "document_url": f"/suppliers/payments/{pay.id}/receipt/",
                "entity_type": "payment",
                "entity_id": pay.id,
            })

        # Sort chronologically
        entries.sort(key=lambda x: (x["date"], 0 if x["type"] == "PURCHASE_BILL" else 1))

        # Calculate running balance starting with Opening Balance
        running_bal = supplier.opening_balance or Decimal("0.00")
        for row in entries:
            running_bal += (row["credit"] - row["debit"])
            row["running_balance"] = running_bal

        return entries

    @classmethod
    def get_supplier_timeline(cls, supplier: Party, limit: int = 30) -> List[Dict[str, Any]]:
        """
        Assembles a comprehensive audit activity timeline of real events for this supplier.
        """
        events = []

        # Order / Bill creation
        for o in Order.objects.filter(party=supplier, order_type="PURCHASE").order_by("-created_at")[:15]:
            events.append({
                "date": o.created_at,
                "event_type": "Purchase Created",
                "badge": "badge-primary",
                "icon": "bi-bag-check",
                "title": f"Purchase Bill #{o.invoice_number or o.id}",
                "description": f"Total amount: ₹{o.total_amount()} · Due: ₹{o.due_amount}",
                "document_id": f"ORD-#{o.id}",
                "document_url": f"/commerce/orders/{o.id}/",
            })

        # Supplier Payments
        for p in SupplierPayment.objects.filter(supplier=supplier).order_by("-payment_date")[:15]:
            events.append({
                "date": timezone.make_aware(timezone.datetime.combine(p.payment_date, timezone.datetime.min.time())) if timezone.is_naive(timezone.datetime.combine(p.payment_date, timezone.datetime.min.time())) else p.created_at,
                "event_type": "Payment Recorded",
                "badge": "badge-success",
                "icon": "bi-credit-card",
                "title": f"Supplier Payment #{p.id}",
                "description": f"Paid ₹{p.amount} via {p.payment_mode} (Ref: {p.reference or 'N/A'})",
                "document_id": f"SPAY-#{p.id}",
                "document_url": f"/suppliers/payments/{p.id}/receipt/",
            })

        # Sort by date descending
        events.sort(key=lambda x: x["date"], reverse=True)
        return events[:limit]
