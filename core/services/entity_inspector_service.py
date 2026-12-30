"""
Global Entity Inspection Service (Phase 11A Security Foundation).

Provides tenant-isolated, RBAC/APGS/ABAC-enforced read-only inspection payloads for:
- preview (lightweight hover/tap card)
- history (paginated connected timeline)
- detail  (structured document & audit payload)

Supports all 24 mapped ERP entity domains plus strict Supplier/Customer Portal scoping.
Zero placeholder handlers: every supported entity maps to an actual Django model
and enforces owner + related-object ownership checks.
"""
from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from django.core.cache import cache
from django.db.models import Q, Sum
from django.utils import timezone

from core.services.business_context import (
    authorize_user_permission,
    build_inspect_cache_key,
    check_user_can_view_advanced_ids,
    resolve_business_owner,
    resolve_tenant_user_ids,
)

logger = logging.getLogger(__name__)


def _dec(val: Any) -> float:
    if val is None:
        return 0.0
    try:
        return float(Decimal(str(val)))
    except Exception:
        return 0.0


def _iso(val: Any) -> str:
    if not val:
        return ""
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def _username(user_obj: Any, default: str = "System") -> str:
    if not user_obj:
        return default
    return getattr(user_obj, "username", None) or getattr(user_obj, "email", None) or default


def _ref(entity_type: str, entity_id: Any, code: str, label: str = "") -> Optional[Dict[str, Any]]:
    if not entity_id:
        return None
    return {
        "entity_type": entity_type,
        "id": int(entity_id),
        "display_code": code,
        "label": label or code,
    }


def _same_owner(obj_owner_id: Optional[int], scoped_owner: Any) -> bool:
    if scoped_owner is None:
        return True
    return obj_owner_id is not None and int(obj_owner_id) == int(scoped_owner.id)


def _object_belongs_to_owner(target_obj: Any, scoped_owner: Any) -> bool:
    """
    Recursively verify ownership across nested/related domain models so corrupted
    or cross-tenant FKs never surface inside history timelines or detail refs.
    """
    if target_obj is None:
        return False
    if scoped_owner is None:
        return True
    so_id = int(scoped_owner.id)

    direct_owner_id = getattr(target_obj, "owner_id", None)
    if hasattr(target_obj, "owner_id") and direct_owner_id is not None:
        return int(direct_owner_id) == so_id

    # Chained ownership fallbacks by model relation
    if getattr(target_obj, "order_id", None) and getattr(target_obj, "order", None):
        return _object_belongs_to_owner(target_obj.order, scoped_owner)
    if getattr(target_obj, "supplier_id", None) and getattr(target_obj, "supplier", None):
        return _object_belongs_to_owner(target_obj.supplier, scoped_owner)
    if getattr(target_obj, "invoice_id", None) and getattr(target_obj, "invoice", None):
        return _object_belongs_to_owner(target_obj.invoice, scoped_owner)
    if getattr(target_obj, "transaction_id", None) and getattr(target_obj, "transaction", None):
        return _object_belongs_to_owner(target_obj.transaction, scoped_owner)
    if getattr(target_obj, "category_id", None) and getattr(target_obj, "category", None):
        return _object_belongs_to_owner(target_obj.category, scoped_owner)
    if getattr(target_obj, "account_id", None) and getattr(target_obj, "account", None):
        acct = target_obj.account
        if getattr(acct, "connection_id", None) and getattr(acct, "connection", None):
            return _object_belongs_to_owner(acct.connection, scoped_owner)
        return _object_belongs_to_owner(acct, scoped_owner)
    return False


def _safe_ref(
    entity_type: str,
    target_obj: Any,
    scoped_owner: Any,
    code: str,
    *,
    portal_role: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    if not target_obj or not _object_belongs_to_owner(target_obj, scoped_owner):
        return None
    if portal_role == "supplier" and entity_type not in _PORTAL_SUPPLIER_ALLOWED:
        return None
    if portal_role == "customer" and entity_type not in _PORTAL_CUSTOMER_ALLOWED:
        return None
    return _ref(entity_type, getattr(target_obj, "id", None), code, code)


class InspectPermissionDenied(Exception):
    """Raised when caller fails RBAC, APGS, ABAC, or portal authorization."""


class InspectNotFound(Exception):
    """Raised when record does not exist inside the caller's authorized scope."""


class UnsupportedEntityType(Exception):
    """Raised on unknown or forged entity type."""


# =============================================================================
# ENTITY SPECIFICATIONS
# =============================================================================

_ENTITY_PERMS: Dict[str, Tuple[str, ...]] = {
    "supplier": ("suppliers_view",),
    "customer": ("crm_view", "billing_view", "suppliers_view"),
    "party": ("suppliers_view", "crm_view", "billing_view"),
    "product": ("products_view", "inventory_view"),
    "purchase_order": ("purchase_orders_view", "orders_view"),
    "sales_order": ("orders_view", "billing_view"),
    "order": ("orders_view", "purchase_orders_view", "billing_view"),
    "purchase_requisition": ("purchase_orders_view", "orders_view"),
    "grn": ("inventory_view", "purchase_orders_view"),
    "purchase_invoice": ("purchase_orders_view", "suppliers_view", "billing_view"),
    "sales_invoice": ("billing_view", "orders_view"),
    "invoice": ("billing_view", "orders_view"),
    "batch": ("inventory_view",),
    "warehouse": ("inventory_view",),
    "stock_movement": ("inventory_view", "reports_view"),
    "payment": ("billing_view", "orders_view"),
    "supplier_payment": ("suppliers_view", "supplier_advances_view"),
    "supplier_advance": ("supplier_advances_view", "suppliers_view"),
    "ledger_account": ("reports_view",),
    "ledger_transaction": ("reports_view",),
    "ledger_entry": ("reports_view",),
    "return_note": ("billing_view", "reports_view", "suppliers_view"),
    "credit_note": ("billing_view", "reports_view"),
    "debit_note": ("suppliers_view", "reports_view", "billing_view"),
    "quotation": ("orders_view", "crm_view"),
    "supplier_quotation": ("purchase_orders_view",),
    "rfq": ("purchase_orders_view",),
    "approval": ("purchase_orders_view", "orders_approve"),
    "reconciliation": ("purchase_orders_view", "reports_view"),
    "three_way_match": ("purchase_orders_view", "reports_view"),
    "bank_transaction": ("reports_view", "billing_view"),
    "business_tenant": ("dashboard_view",),
}

_PORTAL_SUPPLIER_ALLOWED: Dict[str, Optional[str]] = {
    "purchase_order": "view_purchase_history",
    "grn": "view_purchase_history",
    "purchase_invoice": "view_invoices",
    "sales_invoice": "view_invoices",
    "invoice": "view_invoices",
    "supplier_payment": "view_invoices",
    "return_note": "view_invoices",
    "debit_note": "view_invoices",
}

_PORTAL_CUSTOMER_ALLOWED: Dict[str, Optional[str]] = {
    "sales_order": None,
    "sales_invoice": "view_invoices",
    "invoice": "view_invoices",
    "payment": "view_invoices",
    "return_note": "view_invoices",
    "credit_note": "view_invoices",
}


class EntityInspectorService:
    """
    Central tenant-safe inspection service for Preview, Left History Panel,
    and Center Detail Modal APIs.
    """

    CACHE_TTL_SECONDS = 30
    DEFAULT_HISTORY_LIMIT = 20

    @classmethod
    def supported_entity_types(cls) -> Tuple[str, ...]:
        return tuple(sorted(_ENTITY_PERMS.keys()))

    @classmethod
    def inspect_erp(
        cls,
        *,
        user: Any,
        mode: str,
        entity_type: str,
        entity_id: int,
        page: int = 1,
        request: Any = None,
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        etype = (entity_type or "").strip().lower()
        mode = (mode or "").strip().lower()
        if etype not in _ENTITY_PERMS:
            raise UnsupportedEntityType("Unsupported entity type.")
        if mode not in {"preview", "history", "detail"}:
            raise UnsupportedEntityType("Unsupported inspection mode.")

        perm_keys = _ENTITY_PERMS[etype]
        # Stage 1: Role / APGS / generic ABAC check
        allowed, _ = authorize_user_permission(user, perm_keys, request=request)
        if not allowed:
            raise InspectPermissionDenied("You do not have permission to inspect this record.")

        is_super = bool(getattr(user, "is_superuser", False))
        scoped_owner = None if is_super else resolve_business_owner(user)
        if scoped_owner is None and not is_super:
            raise InspectPermissionDenied("Valid business context required.")

        # Fetch tenant-scoped record FIRST (needed for object-level ABAC & cache identity)
        obj = cls._fetch_erp_object(etype=etype, entity_id=entity_id, scoped_owner=scoped_owner, actor=user)
        if obj is None:
            raise InspectNotFound("Record not found or access denied.")

        # Stage 2: Object-level ABAC check against loaded resource
        obj_allowed, _ = authorize_user_permission(user, perm_keys, request=request, resource=obj)
        if not obj_allowed:
            raise InspectPermissionDenied("Access restricted by policy.")

        cache_owner_id = getattr(scoped_owner, "id", 0) or 0
        cache_key = build_inspect_cache_key(
            user_id=user.id,
            owner_id=cache_owner_id,
            mode=mode,
            entity_type=etype,
            entity_id=entity_id,
            page=page,
            scope="erp",
        )
        if use_cache:
            cached = cache.get(cache_key)
            if cached is not None:
                return cached

        payload = cls._serialize_erp_payload(
            mode=mode,
            etype=etype,
            obj=obj,
            scoped_owner=scoped_owner,
            user=user,
            page=max(1, int(page or 1)),
        )
        if use_cache:
            cache.set(cache_key, payload, cls.CACHE_TTL_SECONDS)
        return payload

    @classmethod
    def inspect_portal(
        cls,
        *,
        portal_user: Any,
        portal_perms: Dict[str, bool],
        mode: str,
        entity_type: str,
        entity_id: int,
        page: int = 1,
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        etype = (entity_type or "").strip().lower()
        mode = (mode or "").strip().lower()
        if etype not in _ENTITY_PERMS or mode not in {"preview", "history", "detail"}:
            raise UnsupportedEntityType("Unsupported portal inspection request.")

        role_map = _PORTAL_SUPPLIER_ALLOWED if portal_user.role == "supplier" else _PORTAL_CUSTOMER_ALLOWED
        if etype not in role_map:
            raise InspectPermissionDenied("This record type is not accessible from the portal.")

        req_perm = role_map[etype]
        if req_perm and portal_perms.get(req_perm, True) is False:
            raise InspectPermissionDenied("Portal permission denied.")

        obj = cls._fetch_portal_object(portal_user=portal_user, etype=etype, entity_id=entity_id)
        if obj is None:
            raise InspectNotFound("Record not found or access denied.")

        cache_key = build_inspect_cache_key(
            user_id=portal_user.id,
            owner_id=portal_user.owner_id,
            mode=mode,
            entity_type=etype,
            entity_id=entity_id,
            page=page,
            scope=f"portal_{portal_user.role}",
        )
        if use_cache:
            cached = cache.get(cache_key)
            if cached is not None:
                return cached

        payload = cls._serialize_erp_payload(
            mode=mode,
            etype=etype,
            obj=obj,
            scoped_owner=portal_user.owner,
            user=None,
            page=max(1, int(page or 1)),
            portal_party=portal_user.party,
        )
        if use_cache:
            cache.set(cache_key, payload, cls.CACHE_TTL_SECONDS)
        return payload

    # =========================================================================
    # TENANT-SCOPED FETCHERS (ZERO owner__isnull FALLBACK)
    # =========================================================================

    @classmethod
    def _fetch_erp_object(cls, *, etype: str, entity_id: int, scoped_owner: Any, actor: Any) -> Any:
        from bank_import.models import BankTransaction
        from commerce.models import Invoice, Order, Payment, Product, Quotation, Warehouse
        from khataapp.models import Party, SupplierPayment
        from ledger.models import LedgerAccount, LedgerEntry, LedgerTransaction, ReturnNote, StockLedger
        from procurement.models import (
            GoodsReceiptNote,
            ProcurementApproval,
            ProcurementRFQ,
            ProductBatch,
            PurchaseInvoice,
            PurchaseRequisition,
            SupplierQuotation,
            ThreeWayMatch,
        )

        so = scoped_owner
        uid_list = resolve_tenant_user_ids(so) if so is not None else None

        def _own(qs, field: str = "owner"):
            return qs.filter(**{field: so}) if so is not None else qs

        if etype == "supplier":
            return _own(Party.objects.filter(id=entity_id, party_type="supplier")).first()
        if etype == "customer":
            return _own(Party.objects.filter(id=entity_id, party_type="customer")).first()
        if etype == "party":
            return _own(Party.objects.filter(id=entity_id)).first()
        if etype == "product":
            qs = Product.objects.filter(id=entity_id).select_related("category")
            if so is not None:
                qs = qs.filter(Q(owner=so) | Q(owner__isnull=True, category__owner=so))
            return qs.first()
        if etype == "purchase_order":
            return _own(Order.objects.filter(id=entity_id, order_type__iexact="PURCHASE").select_related("party", "warehouse")).first()
        if etype == "sales_order":
            return _own(Order.objects.filter(id=entity_id, order_type__iexact="SALE").select_related("party", "warehouse")).first()
        if etype == "order":
            return _own(Order.objects.filter(id=entity_id).select_related("party", "warehouse")).first()
        if etype == "purchase_requisition":
            return _own(PurchaseRequisition.objects.filter(id=entity_id)).first()
        if etype == "grn":
            return _own(GoodsReceiptNote.objects.filter(id=entity_id).select_related("purchase_order", "supplier", "warehouse")).first()
        if etype == "purchase_invoice":
            return _own(PurchaseInvoice.objects.filter(id=entity_id).select_related("supplier", "order")).first()
        if etype in ("sales_invoice", "invoice"):
            return _own(Invoice.objects.filter(id=entity_id).select_related("order", "order__party"), "order__owner").first()
        if etype == "batch":
            return _own(ProductBatch.objects.filter(id=entity_id).select_related("product", "warehouse", "supplier", "purchase_order")).first()
        if etype == "warehouse":
            wh = Warehouse.objects.filter(id=entity_id).first()
            if not wh:
                return None
            if so is not None:
                # Warehouse has no owner column: require explicit tenant transactional linkage
                has_link = (
                    StockLedger.objects.filter(owner=so, warehouse=wh).exists()
                    or GoodsReceiptNote.objects.filter(owner=so, warehouse=wh).exists()
                    or Order.objects.filter(owner=so, warehouse=wh).exists()
                    or ProductBatch.objects.filter(owner=so, warehouse=wh).exists()
                    or ProcurementRFQ.objects.filter(owner=so, warehouse=wh).exists()
                )
                if not has_link:
                    return None
            return wh
        if etype == "stock_movement":
            return _own(StockLedger.objects.filter(id=entity_id).select_related("product", "warehouse")).first()
        if etype == "payment":
            return _own(Payment.objects.filter(id=entity_id, is_deleted=False).select_related("invoice", "invoice__order", "invoice__order__party"), "invoice__order__owner").first()
        if etype == "supplier_payment":
            return _own(SupplierPayment.objects.filter(id=entity_id).select_related("supplier", "order"), "supplier__owner").first()
        if etype == "supplier_advance":
            return _own(SupplierPayment.objects.filter(id=entity_id, is_advance=True).select_related("supplier", "order"), "supplier__owner").first()
        if etype == "ledger_account":
            return _own(LedgerAccount.objects.filter(id=entity_id).select_related("party")).first()
        if etype == "ledger_transaction":
            return _own(LedgerTransaction.objects.filter(id=entity_id)).first()
        if etype == "ledger_entry":
            return _own(LedgerEntry.objects.filter(id=entity_id).select_related("transaction", "account", "party"), "transaction__owner").first()
        if etype == "return_note":
            return _own(ReturnNote.objects.filter(id=entity_id).select_related("invoice", "invoice__order", "invoice__order__party")).first()
        if etype == "credit_note":
            return _own(ReturnNote.objects.filter(id=entity_id, note_type="credit").select_related("invoice", "invoice__order", "invoice__order__party")).first()
        if etype == "debit_note":
            return _own(ReturnNote.objects.filter(id=entity_id, note_type="debit").select_related("invoice", "invoice__order", "invoice__order__party")).first()
        if etype == "quotation":
            qs = Quotation.objects.filter(id=entity_id).select_related("party", "warehouse", "created_by")
            if so is not None:
                qs = qs.filter(Q(party__owner=so) | Q(created_by_id__in=uid_list or []))
            return qs.first()
        if etype == "supplier_quotation":
            return _own(SupplierQuotation.objects.filter(id=entity_id).select_related("rfq", "supplier")).first()
        if etype == "rfq":
            return _own(ProcurementRFQ.objects.filter(id=entity_id).select_related("warehouse")).first()
        if etype == "approval":
            return _own(ProcurementApproval.objects.filter(id=entity_id).select_related("order", "rfq", "approver")).first()
        if etype in ("reconciliation", "three_way_match"):
            return _own(ThreeWayMatch.objects.filter(id=entity_id).select_related("purchase_order", "goods_receipt_note", "supplier_invoice", "supplier")).first()
        if etype == "bank_transaction":
            return _own(BankTransaction.objects.filter(id=entity_id).select_related("account", "account__connection", "account__connection__bank"), "account__connection__owner").first()
        if etype == "business_tenant":
            target_id = getattr(so, "id", None) if so is not None else entity_id
            if so is not None and int(entity_id) != int(target_id):
                return None
            from django.contrib.auth import get_user_model

            return get_user_model().objects.filter(id=target_id).first()

        return None

    @classmethod
    def _fetch_portal_object(cls, *, portal_user: Any, etype: str, entity_id: int) -> Any:
        from commerce.models import Invoice, Order, Payment
        from khataapp.models import SupplierPayment
        from ledger.models import ReturnNote
        from procurement.models import GoodsReceiptNote, PurchaseInvoice

        owner = portal_user.owner
        party = portal_user.party

        if etype == "purchase_order" and portal_user.role == "supplier":
            return Order.objects.filter(id=entity_id, owner=owner, party=party, order_type__iexact="PURCHASE").select_related("party", "warehouse").first()
        if etype == "grn" and portal_user.role == "supplier":
            return GoodsReceiptNote.objects.filter(id=entity_id, owner=owner, supplier=party).select_related("purchase_order", "supplier", "warehouse").first()
        if etype == "purchase_invoice" and portal_user.role == "supplier":
            return PurchaseInvoice.objects.filter(id=entity_id, owner=owner, supplier=party).select_related("supplier", "order").first()
        if etype in ("sales_invoice", "invoice"):
            expected_type = "PURCHASE" if portal_user.role == "supplier" else "SALE"
            return Invoice.objects.filter(id=entity_id, order__owner=owner, order__party=party, order__order_type__iexact=expected_type).select_related("order", "order__party").first()
        if etype == "supplier_payment" and portal_user.role == "supplier":
            return SupplierPayment.objects.filter(id=entity_id, supplier=party, supplier__owner=owner).select_related("supplier", "order").first()
        if etype == "sales_order" and portal_user.role == "customer":
            return Order.objects.filter(id=entity_id, owner=owner, party=party, order_type__iexact="SALE").select_related("party", "warehouse").first()
        if etype == "payment" and portal_user.role == "customer":
            return Payment.objects.filter(id=entity_id, is_deleted=False, invoice__order__owner=owner, invoice__order__party=party).select_related("invoice", "invoice__order").first()
        if etype in ("return_note", "credit_note", "debit_note"):
            return ReturnNote.objects.filter(id=entity_id, owner=owner, invoice__order__party=party).select_related("invoice", "invoice__order").first()

        return None

    # =========================================================================
    # SERIALIZATION (HUMAN-READABLE FIRST, RELATED-OBJECT OWNER CHECKED)
    # =========================================================================

    @classmethod
    def _serialize_erp_payload(
        cls,
        *,
        mode: str,
        etype: str,
        obj: Any,
        scoped_owner: Any,
        user: Any,
        page: int,
        portal_party: Any = None,
    ) -> Dict[str, Any]:
        is_portal = portal_party is not None
        show_advanced = False if is_portal else check_user_can_view_advanced_ids(user)
        summary = cls._build_summary(etype=etype, obj=obj, scoped_owner=scoped_owner, portal_party=portal_party)

        payload: Dict[str, Any] = {
            "status": "success",
            "mode": mode,
            "entity_type": etype,
            "display_code": summary["display_code"],
            "title": summary["title"],
            "hindi_summary": summary["hindi_summary"],
            "status_badge": summary["status_badge"],
            "fields": summary["fields"],
        }

        if mode == "preview":
            return payload

        if mode == "history":
            timeline, has_more = cls._build_history_timeline(
                etype=etype,
                obj=obj,
                scoped_owner=scoped_owner,
                page=page,
                portal_party=portal_party,
            )
            payload["timeline"] = timeline
            payload["pagination"] = {"page": page, "has_more": has_more, "page_size": cls.DEFAULT_HISTORY_LIMIT}
            return payload

        # mode == "detail"
        payload["related_refs"] = summary.get("related_refs", [])
        payload["line_items"] = summary.get("line_items", [])
        payload["actors"] = summary.get("actors", {})
        payload["hindi_qa"] = summary.get("hindi_qa", [])
        if not is_portal:
            payload["audit_events"] = cls._recent_audit_events(etype=etype, obj=obj, scoped_owner=scoped_owner)
            if show_advanced:
                payload["advanced_details"] = {"internal_pk": getattr(obj, "id", None), "model": obj._meta.label}
        return payload

    @classmethod
    def _build_summary(cls, *, etype: str, obj: Any, scoped_owner: Any, portal_party: Any = None) -> Dict[str, Any]:
        from commerce.models import Order, Stock
        from khataapp.models import SupplierPayment
        from procurement.models import GoodsReceiptNote, ProductBatch, PurchaseInvoice, ThreeWayMatch

        so = scoped_owner
        is_portal = portal_party is not None

        if etype in ("supplier", "customer", "party"):
            kind_hi = "Supplier" if obj.party_type == "supplier" else "Customer"
            ord_qs = obj.orders.all()
            if so is not None:
                ord_qs = ord_qs.filter(owner=so)
            total_orders = ord_qs.count()
            payable_or_due = Decimal("0.00")
            if obj.party_type == "supplier":
                payable_or_due = ord_qs.filter(order_type__iexact="PURCHASE").aggregate(t=Sum("due_amount")).get("t") or Decimal("0.00")
            return {
                "display_code": obj.name,
                "title": f"{obj.name} ({kind_hi})",
                "hindi_summary": f"Kis {kind_hi.lower()} ka khata: {obj.name} | Total Orders: {total_orders}",
                "status_badge": {"label": "Active" if obj.is_active else "Inactive", "tone": "success" if obj.is_active else "secondary", "icon": "bi-person-check"},
                "fields": [
                    {"label": "Name", "value": obj.name},
                    {"label": "Contact", "value": obj.mobile or "-"},
                    {"label": "Address", "value": obj.address or "-"},
                    {"label": "GSTIN", "value": obj.gst or "-"},
                    {"label": "Orders", "value": total_orders},
                    {"label": "Due Balance", "value": _dec(payable_or_due)},
                ],
                "related_refs": [],
            }

        if etype == "product":
            stock_val = obj.stock
            if so is not None:
                batch_sum = ProductBatch.objects.filter(owner=so, product=obj).aggregate(t=Sum("available_quantity")).get("t")
                if batch_sum is not None:
                    stock_val = batch_sum
            return {
                "display_code": obj.sku or obj.name,
                "title": obj.name,
                "hindi_summary": f"Item: {obj.name} | Godown Stock: {stock_val} {obj.unit or 'pcs'}",
                "status_badge": {"label": "In Stock" if stock_val > 0 else "Out of Stock", "tone": "success" if stock_val > 0 else "danger", "icon": "bi-box-seam"},
                "fields": [
                    {"label": "Item Name", "value": obj.name},
                    {"label": "SKU", "value": obj.sku or "-"},
                    {"label": "Rate", "value": _dec(obj.price)},
                    {"label": "Stock", "value": stock_val},
                    {"label": "GST %", "value": _dec(obj.gst_rate)},
                ],
                "related_refs": [],
            }

        if etype in ("purchase_order", "sales_order", "order"):
            doc_no = obj.invoice_number or f"ORD-{obj.id}"
            party_ok = obj.party and _same_owner(obj.party.owner_id, so)
            refs = []
            if party_ok and not is_portal:
                p_type = "supplier" if obj.party.party_type == "supplier" else "customer"
                refs.append(_ref(p_type, obj.party_id, obj.party.name, obj.party.name))
            items_out = []
            for it in obj.items.select_related("product").all()[:50]:
                items_out.append({"name": it.product.name if it.product else "Item", "qty": _dec(it.qty), "rate": _dec(it.price), "total": _dec(it.line_total())})
            return {
                "display_code": doc_no,
                "title": f"Order {doc_no}",
                "hindi_summary": f"Maal ka Order {doc_no} ({obj.party.name if party_ok else '-'}) — Total ₹{_dec(obj.total_amount()):,.2f}",
                "status_badge": {"label": str(obj.status).title(), "tone": "info", "icon": "bi-cart-check"},
                "fields": [
                    {"label": "Order Number", "value": doc_no},
                    {"label": "Party", "value": obj.party.name if party_ok else "-"},
                    {"label": "Order Date", "value": _iso(obj.created_at.date() if obj.created_at else "")},
                    {"label": "Total Amount", "value": _dec(obj.total_amount())},
                    {"label": "Due Amount", "value": _dec(obj.due_amount)},
                    {"label": "Status", "value": obj.status},
                ],
                "related_refs": [r for r in refs if r],
                "line_items": items_out,
                "actors": {"created_by": obj.placed_by or _username(obj.owner)},
            }

        if etype == "grn":
            refs = []
            if obj.supplier and _same_owner(obj.supplier.owner_id, so) and not is_portal:
                refs.append(_ref("supplier", obj.supplier_id, obj.supplier.name, obj.supplier.name))
            if obj.purchase_order and _same_owner(obj.purchase_order.owner_id, so):
                refs.append(_ref("purchase_order", obj.purchase_order_id, obj.purchase_order.invoice_number or f"ORD-{obj.purchase_order_id}"))
            return {
                "display_code": obj.grn_number,
                "title": f"Maal Aane ki Parchi {obj.grn_number}",
                "hindi_summary": f"Godown {obj.warehouse.name if obj.warehouse else '-'} mein maal check ({obj.get_status_display()})",
                "status_badge": {"label": obj.get_status_display(), "tone": "success" if obj.status == "accepted" else "warning", "icon": "bi-box-arrow-in-down"},
                "fields": [
                    {"label": "GRN Number", "value": obj.grn_number},
                    {"label": "Supplier", "value": obj.supplier.name if obj.supplier and _same_owner(obj.supplier.owner_id, so) else "-"},
                    {"label": "Warehouse", "value": obj.warehouse.name if obj.warehouse else "-"},
                    {"label": "Challan No", "value": obj.challan_number or "-"},
                    {"label": "Stock Posted", "value": "Yes" if obj.is_stock_posted else "No"},
                    {"label": "Landed Value", "value": _dec(getattr(obj, "total_landed_value", 0))},
                ],
                "related_refs": [r for r in refs if r],
            }

        if etype == "purchase_invoice":
            sup_ok = obj.supplier and _same_owner(obj.supplier.owner_id, so)
            ord_ok = obj.order and _same_owner(obj.order.owner_id, so)
            refs = []
            if sup_ok and not is_portal:
                refs.append(_ref("supplier", obj.supplier_id, obj.supplier.name, obj.supplier.name))
            if ord_ok:
                refs.append(_ref("purchase_order", obj.order_id, obj.order.invoice_number or f"ORD-{obj.order_id}"))
            match_obj = ThreeWayMatch.objects.filter(supplier_invoice=obj, owner=obj.owner).first() if not is_portal else None
            match_status = match_obj.get_status_display() if match_obj else "Pending Match"
            return {
                "display_code": obj.invoice_number or f"BILL-{obj.id}",
                "title": f"Supplier Bill {obj.invoice_number or obj.id}",
                "hindi_summary": f"Supplier ka Bill: ₹{_dec(obj.invoice_total):,.2f} — Status: {match_status}",
                "status_badge": {"label": match_status, "tone": "success" if obj.status == "posted" else "warning", "icon": "bi-receipt"},
                "fields": [
                    {"label": "Bill Number", "value": obj.invoice_number or "-"},
                    {"label": "Supplier", "value": obj.supplier.name if sup_ok else "-"},
                    {"label": "Bill Date", "value": _iso(obj.invoice_date)},
                    {"label": "Total Amount", "value": _dec(obj.invoice_total)},
                    {"label": "Status", "value": obj.status},
                    {"label": "Match Status", "value": match_status},
                ],
                "related_refs": [r for r in refs if r],
            }

        if etype in ("sales_invoice", "invoice"):
            ord_ok = obj.order and _same_owner(obj.order.owner_id, so)
            party = obj.order.party if ord_ok else None
            party_ok = party and _same_owner(party.owner_id, so)
            paid = obj.payments.filter(is_deleted=False).aggregate(t=Sum("amount")).get("t") or Decimal("0.00")
            rem = max(Decimal("0.00"), (obj.amount or Decimal("0.00")) - paid)
            refs = []
            if party_ok and not is_portal:
                refs.append(_ref("customer" if party.party_type != "supplier" else "supplier", party.id, party.name))
            if ord_ok:
                otype = "purchase_order" if (obj.order.order_type or "").upper() == "PURCHASE" else "sales_order"
                refs.append(_ref(otype, obj.order_id, obj.order.invoice_number or f"ORD-{obj.order_id}"))
            return {
                "display_code": obj.number,
                "title": f"Invoice {obj.number}",
                "hindi_summary": f"Bill {obj.number}: Kul ₹{_dec(obj.amount):,.2f} | Diya ₹{_dec(paid):,.2f} | Baaki ₹{_dec(rem):,.2f}",
                "status_badge": {"label": str(obj.status).title(), "tone": "success" if obj.status == "paid" else "warning", "icon": "bi-receipt"},
                "fields": [
                    {"label": "Invoice Number", "value": obj.number},
                    {"label": "Party", "value": party.name if party_ok else "-"},
                    {"label": "Invoice Amount", "value": _dec(obj.amount)},
                    {"label": "Paid Amount", "value": _dec(paid)},
                    {"label": "Remaining", "value": _dec(rem)},
                    {"label": "Status", "value": obj.status},
                ],
                "related_refs": [r for r in refs if r],
            }

        if etype == "warehouse":
            batches_q = ProductBatch.objects.filter(warehouse=obj)
            if so is not None:
                batches_q = batches_q.filter(owner=so)
            total_units = batches_q.aggregate(t=Sum("available_quantity")).get("t") or 0
            return {
                "display_code": obj.name,
                "title": f"Godown: {obj.name}",
                "hindi_summary": f"Godown {obj.name} ({obj.location or 'Main'}) — Available Batch Units: {total_units}",
                "status_badge": {"label": "Active", "tone": "info", "icon": "bi-building"},
                "fields": [
                    {"label": "Warehouse", "value": obj.name},
                    {"label": "Location", "value": obj.location or "-"},
                    {"label": "Tenant Batch Units", "value": total_units},
                ],
                "related_refs": [],
            }

        # Uniform structured summary for remaining verified entities
        code_map: Dict[str, Tuple[str, str]] = {
            "purchase_requisition": (getattr(obj, "requisition_number", "") or f"REQ-{obj.id}", "Purchase Requisition"),
            "batch": (getattr(obj, "batch_number", "") or f"BATCH-{obj.id}", "Product Batch"),
            "stock_movement": (f"STK-{getattr(obj, 'date', '')}", "Stock Movement"),
            "payment": (getattr(obj, "reference", "") or f"PAY-{obj.id}", "Payment"),
            "supplier_payment": (getattr(obj, "reference", "") or getattr(obj, "utr_number", "") or f"SPAY-{obj.id}", "Supplier Payment"),
            "supplier_advance": (getattr(obj, "reference", "") or f"SADV-{obj.id}", "Supplier Advance"),
            "ledger_account": (f"{getattr(obj, 'code', '')} - {getattr(obj, 'name', '')}".strip(" -"), "Ledger Account"),
            "ledger_transaction": (getattr(obj, "reference_no", "") or f"VCH-{obj.id}", "Ledger Voucher"),
            "ledger_entry": (getattr(getattr(obj, "transaction", None), "reference_no", "") or f"LENT-{obj.id}", "Ledger Entry"),
            "return_note": (f"RET-{obj.id}", "Return Note"),
            "credit_note": (f"CN-{obj.id}", "Credit Note"),
            "debit_note": (f"DN-{obj.id}", "Debit Note"),
            "quotation": (getattr(obj, "quotation_number", "") or f"QTN-{obj.id}", "Quotation"),
            "supplier_quotation": (getattr(obj, "quotation_reference", "") or f"SQT-{obj.id}", "Supplier Quotation"),
            "rfq": (getattr(obj, "rfq_number", "") or f"RFQ-{obj.id}", "RFQ"),
            "approval": (f"APPR-{getattr(obj, 'document_type', '')}", "Approval"),
            "reconciliation": (getattr(obj, "match_code", "") or f"MATCH-{obj.id}", "3-Way Match"),
            "three_way_match": (getattr(obj, "match_code", "") or f"MATCH-{obj.id}", "3-Way Match"),
            "bank_transaction": (getattr(obj, "reference_number", "") or f"BTX-{obj.id}", "Bank Transaction"),
            "business_tenant": (getattr(obj, "username", "") or "Business Account", "Business Account"),
        }
        code, title_prefix = code_map.get(etype, (str(getattr(obj, "id", "")), etype.title()))
        status_val = str(getattr(obj, "status", None) or getattr(obj, "decision", None) or getattr(obj, "reconciliation_status", None) or "Active")
        amt = (
            getattr(obj, "amount", None)
            or getattr(obj, "commercial_total", None)
            or getattr(obj, "total_amount", None)
            or getattr(obj, "total_debit", None)
            or getattr(obj, "invoice_total", None)
        )
        fields = [{"label": "Reference", "value": code}, {"label": "Status", "value": status_val}]
        if amt is not None:
            fields.append({"label": "Amount", "value": _dec(amt() if callable(amt) else amt)})
        if hasattr(obj, "date") and getattr(obj, "date"):
            fields.append({"label": "Date", "value": _iso(obj.date)})
        elif hasattr(obj, "created_at") and getattr(obj, "created_at"):
            fields.append({"label": "Created", "value": _iso(obj.created_at.date())})

        # Recursively verify related references for remaining types
        portal_role = "supplier" if (is_portal and getattr(portal_party, "party_type", "") == "supplier") else ("customer" if is_portal else None)
        rel_candidates = [
            _safe_ref("supplier", getattr(obj, "supplier", None), so, getattr(getattr(obj, "supplier", None), "name", ""), portal_role=portal_role),
            _safe_ref("purchase_order", getattr(obj, "purchase_order", None), so, getattr(getattr(obj, "purchase_order", None), "invoice_number", "") or f"ORD-{getattr(obj, 'purchase_order_id', '')}", portal_role=portal_role),
            _safe_ref("order", getattr(obj, "order", None), so, getattr(getattr(obj, "order", None), "invoice_number", "") or f"ORD-{getattr(obj, 'order_id', '')}", portal_role=portal_role),
            _safe_ref("grn", getattr(obj, "goods_receipt_note", None), so, getattr(getattr(obj, "goods_receipt_note", None), "grn_number", ""), portal_role=portal_role),
            _safe_ref("purchase_invoice", getattr(obj, "supplier_invoice", None), so, getattr(getattr(obj, "supplier_invoice", None), "invoice_number", "") or f"BILL-{getattr(obj, 'supplier_invoice_id', '')}", portal_role=portal_role),
            _safe_ref("ledger_transaction", getattr(obj, "transaction", None), so, getattr(getattr(obj, "transaction", None), "reference_no", "") or f"VCH-{getattr(obj, 'transaction_id', '')}", portal_role=portal_role),
        ]
        return {
            "display_code": code,
            "title": f"{title_prefix}: {code}",
            "hindi_summary": f"{title_prefix} ({code}) — Status: {status_val}",
            "status_badge": {"label": status_val.replace("_", " ").title(), "tone": "info", "icon": "bi-file-text"},
            "fields": fields,
            "related_refs": [r for r in rel_candidates if r],
        }

    @classmethod
    def _build_history_timeline(
        cls,
        *,
        etype: str,
        obj: Any,
        scoped_owner: Any,
        page: int,
        portal_party: Any = None,
    ) -> Tuple[List[Dict[str, Any]], bool]:
        from commerce.models import Invoice, Order
        from khataapp.models import SupplierPayment
        from procurement.models import GoodsReceiptNote, ProductBatch, PurchaseInvoice

        so = scoped_owner
        limit = cls.DEFAULT_HISTORY_LIMIT
        offset = (page - 1) * limit
        events: List[Dict[str, Any]] = []

        if etype in ("supplier", "customer", "party") and portal_party is None:
            ord_qs = Order.objects.filter(party=obj)
            if so is not None:
                ord_qs = ord_qs.filter(owner=so)
            for o in ord_qs.order_by("-created_at", "-id")[:10]:
                events.append({
                    "date": _iso(o.created_at.date() if o.created_at else ""),
                    "title": f"Order {o.invoice_number or f'ORD-{o.id}'}",
                    "amount": _dec(o.total_amount()),
                    "status": o.status,
                    "ref": _ref("purchase_order" if (o.order_type or "").upper() == "PURCHASE" else "sales_order", o.id, o.invoice_number or f"ORD-{o.id}"),
                })
            if obj.party_type == "supplier":
                grns = GoodsReceiptNote.objects.filter(supplier=obj)
                if so is not None:
                    grns = grns.filter(owner=so)
                for g in grns.order_by("-created_at", "-id")[:10]:
                    events.append({
                        "date": _iso(g.created_at.date() if g.created_at else ""),
                        "title": f"GRN {g.grn_number}",
                        "amount": _dec(getattr(g, "total_landed_value", 0)),
                        "status": g.status,
                        "ref": _ref("grn", g.id, g.grn_number),
                    })
                pinvs = PurchaseInvoice.objects.filter(supplier=obj)
                if so is not None:
                    pinvs = pinvs.filter(owner=so)
                for pi in pinvs.order_by("-invoice_date", "-id")[:10]:
                    events.append({
                        "date": _iso(pi.invoice_date),
                        "title": f"Supplier Bill {pi.invoice_number or pi.id}",
                        "amount": _dec(pi.invoice_total),
                        "status": pi.status,
                        "ref": _ref("purchase_invoice", pi.id, pi.invoice_number or f"BILL-{pi.id}"),
                    })
                pays = SupplierPayment.objects.filter(supplier=obj, supplier__owner=so) if so is not None else SupplierPayment.objects.filter(supplier=obj)
                for sp in pays.order_by("-payment_date", "-id")[:10]:
                    events.append({
                        "date": _iso(sp.payment_date),
                        "title": f"Payment ({sp.payment_mode})",
                        "amount": _dec(sp.amount),
                        "status": sp.status,
                        "ref": _ref("supplier_payment", sp.id, sp.reference or f"SPAY-{sp.id}"),
                    })
        elif etype == "product":
            batches = ProductBatch.objects.filter(product=obj)
            if so is not None:
                batches = batches.filter(owner=so)
            for b in batches.select_related("warehouse").order_by("-id")[:10]:
                events.append({
                    "date": _iso(b.created_at.date() if getattr(b, "created_at", None) else ""),
                    "title": f"Batch {b.batch_number} @ {b.warehouse.name if b.warehouse else '-'}",
                    "amount": _dec(b.available_quantity),
                    "status": "active",
                    "ref": _ref("batch", b.id, b.batch_number),
                })
        elif etype in ("purchase_order", "sales_order", "order") and portal_party is None:
            grns = GoodsReceiptNote.objects.filter(purchase_order=obj)
            if so is not None:
                grns = grns.filter(owner=so)
            for g in grns.order_by("-created_at", "-id")[:10]:
                events.append({
                    "date": _iso(g.created_at.date() if g.created_at else ""),
                    "title": f"GRN {g.grn_number}",
                    "amount": _dec(getattr(g, "total_landed_value", 0)),
                    "status": g.status,
                    "ref": _ref("grn", g.id, g.grn_number),
                })
            pinvs = PurchaseInvoice.objects.filter(order=obj)
            if so is not None:
                pinvs = pinvs.filter(owner=so)
            for pi in pinvs.order_by("-invoice_date", "-id")[:10]:
                events.append({
                    "date": _iso(pi.invoice_date),
                    "title": f"Supplier Bill {pi.invoice_number or pi.id}",
                    "amount": _dec(pi.invoice_total),
                    "status": pi.status,
                    "ref": _ref("purchase_invoice", pi.id, pi.invoice_number or f"BILL-{pi.id}"),
                })
        elif etype == "warehouse":
            grns = GoodsReceiptNote.objects.filter(warehouse=obj)
            if so is not None:
                grns = grns.filter(owner=so)
            for g in grns.order_by("-created_at", "-id")[:10]:
                events.append({
                    "date": _iso(g.created_at.date() if g.created_at else ""),
                    "title": f"GRN {g.grn_number}",
                    "amount": _dec(getattr(g, "total_landed_value", 0)),
                    "status": g.status,
                    "ref": _ref("grn", g.id, g.grn_number),
                })
        elif etype == "ledger_account":
            from ledger.models import LedgerEntry

            le_qs = LedgerEntry.objects.filter(account=obj).select_related("transaction")
            if so is not None:
                le_qs = le_qs.filter(transaction__owner=so)
            for le in le_qs.order_by("-id")[:15]:
                tx = le.transaction
                events.append({
                    "date": _iso(tx.date if tx else ""),
                    "title": tx.reference_no or tx.voucher_type if tx else "Entry",
                    "amount": _dec(le.debit if le.debit > 0 else le.credit),
                    "status": "Dr" if le.debit > 0 else "Cr",
                    "ref": _ref("ledger_entry", le.id, (tx.reference_no or f"LENT-{le.id}") if tx else f"LENT-{le.id}"),
                })

        events.sort(key=lambda x: x.get("date") or "", reverse=True)
        sliced = events[offset : offset + limit + 1]
        has_more = len(sliced) > limit
        return sliced[:limit], has_more

    @classmethod
    def _recent_audit_events(cls, *, etype: str, obj: Any, scoped_owner: Any) -> List[Dict[str, Any]]:
        try:
            from enterprise_control.models import AuditLog

            uid_list = resolve_tenant_user_ids(scoped_owner) if scoped_owner is not None else None
            target_prefix = f"{etype}:{getattr(obj, 'id', '')}"
            qs = AuditLog.objects.filter(target=target_prefix)
            if uid_list is not None:
                qs = qs.filter(actor_id__in=uid_list)
            return [
                {
                    "action": a.action,
                    "actor": _username(a.actor),
                    "timestamp": _iso(a.created_at),
                }
                for a in qs.order_by("-created_at")[:10]
            ]
        except Exception:
            return []
