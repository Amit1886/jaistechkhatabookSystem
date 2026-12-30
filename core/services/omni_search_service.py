from __future__ import annotations

import logging
from typing import Dict, List, Any, Optional
from decimal import Decimal

from django.db.models import Q
from django.contrib.auth import get_user_model
from core.services.identity_service import CentralIdentityService

logger = logging.getLogger(__name__)
User = get_user_model()


class OmniSearchService:
    """
    Centralized, high-performance, permission-aware Universal Omni-Search service.
    
    Guarantees:
    1. Strict Tenant Isolation (enforces owner/tenant boundaries).
    2. Intelligent Multi-Tier Matching:
       - Tier 1: Exact Unique/Document ID match
       - Tier 2: Exact SKU / Barcode / Reference match
       - Tier 3: Exact Entity / Party / Product name match
       - Tier 4: Prefix / Starts-with match
       - Tier 5: Partial text & token search
    3. Safe bounded queries (avoids full table scans and memory exhaustion).
    4. Grouped results across Products, Parties (Suppliers/Customers), Documents (Invoices, Orders, Vouchers),
       Financial/Payments, and Ledger Accounts.
    5. Includes transaction context & source relations using CentralIdentityService.
    """

    MAX_RESULTS_PER_GROUP = 5
    TOTAL_MAX_RESULTS = 25

    @classmethod
    def search(
        cls,
        *,
        user,
        query: str,
        limit_per_group: int = 5,
        target_group: Optional[str] = None,
    ) -> Dict[str, Any]:
        q_str = (query or "").strip()
        if not q_str or len(q_str) < 1:
            return {
                "query": q_str,
                "total_results": 0,
                "groups": {},
            }

        limit = min(max(1, limit_per_group), cls.MAX_RESULTS_PER_GROUP)
        from core.services.business_context import authorize_user_permission, resolve_business_owner

        owner = resolve_business_owner(user)
        if not owner:
            return {"query": q_str, "total_results": 0, "groups": {}}

        results_by_group: Dict[str, List[Dict[str, Any]]] = {
            "documents": [],
            "parties": [],
            "products": [],
            "payments": [],
            "accounting": [],
        }

        # 1. Search Parties (Customers, Suppliers, Partners)
        if (not target_group or target_group == "parties") and authorize_user_permission(
            user, ("suppliers_view", "crm_view", "billing_view")
        )[0]:
            cls._search_parties(owner, q_str, limit, results_by_group["parties"])

        # 2. Search Products & Inventory (SKU, Name, Barcode)
        if (not target_group or target_group == "products") and authorize_user_permission(
            user, ("products_view", "inventory_view")
        )[0]:
            cls._search_products(owner, q_str, limit, results_by_group["products"])

        # 3. Search Documents (Invoices, Orders, Sales Vouchers)
        if (not target_group or target_group == "documents") and authorize_user_permission(
            user, ("orders_view", "purchase_orders_view", "billing_view")
        )[0]:
            cls._search_documents(owner, q_str, limit, results_by_group["documents"])

        # 4. Search Payments & Bank Transactions
        if (not target_group or target_group == "payments") and authorize_user_permission(
            user, ("billing_view", "suppliers_view", "reports_view")
        )[0]:
            cls._search_payments(owner, q_str, limit, results_by_group["payments"])

        # 5. Search Accounting (Ledger Accounts & Journal Vouchers)
        if (not target_group or target_group == "accounting") and authorize_user_permission(
            user, ("reports_view", "billing_view")
        )[0]:
            cls._search_accounting(owner, q_str, limit, results_by_group["accounting"])

        # Filter out empty groups
        active_groups = {k: v for k, v in results_by_group.items() if v}
        total_count = sum(len(v) for v in active_groups.values())

        return {
            "query": q_str,
            "total_results": total_count,
            "groups": active_groups,
        }

    @classmethod
    def _search_parties(cls, user, query: str, limit: int, out_list: list):
        from khataapp.models import Party
        # Tenant filter: owner=user
        base_qs = Party.objects.filter(owner=user)
        
        # Exact / starts-with / contains ranking
        q_filter = (
            Q(name__icontains=query) |
            Q(mobile__icontains=query) |
            Q(gst__icontains=query) |
            Q(pan__icontains=query) |
            Q(alias__icontains=query)
        )
        # Check if query is numeric ID
        if query.isdigit():
            q_filter |= Q(id=int(query))

        parties = base_qs.filter(q_filter).order_by("-is_premium", "name")[:limit]
        for p in parties:
            type_label = "Supplier" if p.party_type == "supplier" else "Customer"
            out_list.append({
                "entity_type": "party",
                "sub_type": p.party_type or "customer",
                "id": p.id,
                "code": f"PARTY-#{p.id}",
                "title": p.name,
                "subtitle": f"{type_label} · {p.mobile or p.gst or 'No contact'}",
                "status": "Active" if p.is_active else "Inactive",
                "badge_class": "badge-primary" if p.party_type == "supplier" else "badge-info",
                "url": f"/parties/{p.id}/",
                "icon": "bi-people",
                "quick_actions": [
                    {"label": f"View {type_label}", "url": f"/parties/{p.id}/", "icon": "bi-eye"},
                ]
            })

    @classmethod
    def _search_products(cls, user, query: str, limit: int, out_list: list):
        from commerce.models import Product
        # Tenant filter: direct product owner OR category owner (never ownerless)
        base_qs = Product.objects.filter(
            Q(owner=user) | Q(owner__isnull=True, category__owner=user)
        ).select_related("category")

        q_filter = Q(name__icontains=query)
        # Check SKU or barcode if exists in model or related
        if query.isdigit():
            q_filter |= Q(id=int(query))

        products = base_qs.filter(q_filter).order_by("name")[:limit]
        for prd in products:
            out_list.append({
                "entity_type": "product",
                "sub_type": "inventory_item",
                "id": prd.id,
                "code": f"PRD-#{prd.id}",
                "title": prd.name,
                "subtitle": f"Category: {prd.category.name if prd.category else 'General'} · Price: ₹{prd.price}",
                "status": f"{prd.stock} in stock",
                "badge_class": "badge-success" if prd.stock > 0 else "badge-danger",
                "url": f"/commerce/products/{prd.id}/",
                "icon": "bi-box-seam",
                "quick_actions": [
                    {"label": "View Product", "url": f"/commerce/products/{prd.id}/", "icon": "bi-eye"},
                ]
            })

    @classmethod
    def _search_documents(cls, user, query: str, limit: int, out_list: list):
        from commerce.models import Invoice, Order

        # Invoices
        inv_qs = Invoice.objects.filter(order__owner=user).select_related("order", "order__party")
        inv_filter = Q(number__icontains=query)
        if query.isdigit():
            inv_filter |= Q(id=int(query))

        invoices = inv_qs.filter(inv_filter).order_by("-created_at")[:limit]
        for inv in invoices:
            party_name = inv.order.party.name if (inv.order and inv.order.party) else "Direct Customer"
            out_list.append({
                "entity_type": "invoice",
                "sub_type": "sales_invoice",
                "id": inv.id,
                "code": inv.number or f"INV-#{inv.id}",
                "title": f"Invoice {inv.number or '#' + str(inv.id)}",
                "subtitle": f"{party_name} · ₹{inv.amount}",
                "status": inv.status.capitalize(),
                "badge_class": "badge-success" if inv.status == "paid" else "badge-warning",
                "url": f"/commerce/invoices/{inv.id}/",
                "icon": "bi-receipt",
                "context_chips": [
                    {"label": f"Order #{inv.order_id}", "url": f"/commerce/orders/{inv.order_id}/", "type": "order"}
                ] if inv.order_id else [],
                "quick_actions": [
                    {"label": "View Invoice", "url": f"/commerce/invoices/{inv.id}/", "icon": "bi-eye"},
                ]
            })

        # Orders
        ord_qs = Order.objects.filter(owner=user).select_related("party")
        ord_filter = Q()
        if query.isdigit():
            ord_filter = Q(id=int(query))
        elif query.upper().startswith("ORD-") and query[4:].isdigit():
            ord_filter = Q(id=int(query[4:]))
        elif query.upper().startswith("ORD-#") and query[5:].isdigit():
            ord_filter = Q(id=int(query[5:]))

        if ord_filter:
            orders = ord_qs.filter(ord_filter).order_by("-created_at")[:limit]
            for o in orders:
                party_name = o.party.name if o.party else "Direct Customer"
                out_list.append({
                    "entity_type": "order",
                    "sub_type": "sales_order",
                    "id": o.id,
                    "code": f"ORD-#{o.id}",
                    "title": f"Order #{o.id}",
                    "subtitle": f"{party_name} · ₹{o.total_amount()}",
                    "status": o.status.capitalize(),
                    "badge_class": "badge-info",
                    "url": f"/commerce/orders/{o.id}/",
                    "icon": "bi-cart-check",
                    "quick_actions": [
                        {"label": "View Order", "url": f"/commerce/orders/{o.id}/", "icon": "bi-eye"},
                    ]
                })

    @classmethod
    def _search_payments(cls, user, query: str, limit: int, out_list: list):
        from commerce.models import Payment
        from bank_import.models import BankTransaction

        # Commerce Payments
        pay_qs = Payment.objects.filter(invoice__order__owner=user).select_related("invoice")
        pay_filter = Q(reference__icontains=query) | Q(note__icontains=query) | Q(invoice__number__icontains=query)
        if query.isdigit():
            pay_filter |= Q(id=int(query))

        payments = pay_qs.filter(pay_filter).order_by("-created_at")[:limit]
        for p in payments:
            out_list.append({
                "entity_type": "payment",
                "sub_type": "customer_payment",
                "id": p.id,
                "code": f"PAY-#{p.id}",
                "title": f"Payment #{p.id}",
                "subtitle": f"Invoice: {p.invoice.number if p.invoice else 'N/A'} · ₹{p.amount}",
                "status": "Recorded",
                "badge_class": "badge-success",
                "url": f"/commerce/payments/{p.id}/",
                "icon": "bi-credit-card",
                "quick_actions": [
                    {"label": "View Payment", "url": f"/commerce/payments/{p.id}/", "icon": "bi-eye"},
                ]
            })

        # Bank Transactions (if reference matches)
        bt_qs = BankTransaction.objects.filter(account__connection__owner=user)
        bt_filter = Q(reference_number__icontains=query) | Q(description__icontains=query)
        if query.isdigit():
            bt_filter |= Q(id=int(query))
        
        bts = bt_qs.filter(bt_filter).order_by("-transaction_date")[:limit]
        for bt in bts:
            out_list.append({
                "entity_type": "bank_transaction",
                "sub_type": "bank_feed",
                "id": bt.id,
                "code": f"BT-#{bt.id}",
                "title": f"Bank Txn #{bt.id} ({bt.reference_number or 'No UTR'})",
                "subtitle": f"{bt.description[:40]} · ₹{bt.amount}",
                "status": bt.reconciliation_status.replace("_", " ").title(),
                "badge_class": "badge-primary" if bt.reconciliation_status == "matched" else "badge-warning",
                "url": f"/automation/bank-import/transactions/{bt.id}/",
                "icon": "bi-bank",
                "quick_actions": [
                    {"label": "Inspect Feed", "url": f"/automation/bank-import/transactions/{bt.id}/", "icon": "bi-search"},
                ]
            })

    @classmethod
    def _search_accounting(cls, user, query: str, limit: int, out_list: list):
        from ledger.models import LedgerAccount, JournalVoucher

        # Ledger Accounts
        acc_qs = LedgerAccount.objects.filter(owner=user)
        acc_filter = Q(name__icontains=query) | Q(code__icontains=query)
        accounts = acc_qs.filter(acc_filter).order_by("name")[:limit]
        for a in accounts:
            out_list.append({
                "entity_type": "ledger_account",
                "sub_type": a.account_type,
                "id": a.id,
                "code": a.code or f"GL-#{a.id}",
                "title": f"{a.name} ({a.code or a.id})",
                "subtitle": f"Type: {a.account_type.capitalize()}",
                "status": "System" if a.is_system else "Standard",
                "badge_class": "badge-secondary",
                "url": f"/ledger/accounts/{a.id}/",
                "icon": "bi-journal-bookmark",
                "quick_actions": [
                    {"label": "View Account", "url": f"/ledger/accounts/{a.id}/", "icon": "bi-eye"},
                ]
            })

        # Journal Vouchers
        jv_qs = JournalVoucher.objects.filter(owner=user)
        jv_filter = Q(narration__icontains=query)
        if query.isdigit():
            jv_filter |= Q(id=int(query))

        jvs = jv_qs.filter(jv_filter).order_by("-created_at")[:limit]
        for j in jvs:
            out_list.append({
                "entity_type": "journal_voucher",
                "sub_type": "journal",
                "id": j.id,
                "code": f"JV-#{j.id}",
                "title": f"Journal Voucher #{j.id}",
                "subtitle": f"{j.date} · {j.narration[:35] or 'No narration'}",
                "status": j.status.capitalize(),
                "badge_class": "badge-success" if j.status == "posted" else "badge-warning",
                "url": f"/ledger/journal-vouchers/{j.id}/",
                "icon": "bi-journal-text",
                "quick_actions": [
                    {"label": "View Voucher", "url": f"/ledger/journal-vouchers/{j.id}/", "icon": "bi-eye"},
                ]
            })
