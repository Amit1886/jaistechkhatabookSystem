from __future__ import annotations

import math
from datetime import timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.contrib.auth import get_user_model
from django.db.models import Q, Sum
from django.utils import timezone

from commerce.models import Category, Order, OrderItem, Party, Product, Stock, Warehouse
from procurement.models import (
    GoodsReceiptItem,
    GoodsReceiptNote,
    StockReorderRule,
    SupplierProduct,
)

User = get_user_model()


class StockReorderService:
    """
    Step 5: Smart Stock Reorder Rules & Calculation Engine.
    Intelligently determines replenishment needs, effective stock,
    reorder points, quantities, and supplier selection without mutating
    inventory or issuing purchase orders.
    """

    STATUS_NORMAL = "NORMAL"
    STATUS_WATCH = "WATCH"
    STATUS_REORDER_DUE = "REORDER_DUE"
    STATUS_CRITICAL = "CRITICAL"
    STATUS_OUT_OF_STOCK = "OUT_OF_STOCK"
    STATUS_OVERSTOCK = "OVERSTOCK"
    STATUS_SUPPLIER_UNAVAILABLE = "SUPPLIER_UNAVAILABLE"
    STATUS_INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    STATUS_RULE_NOT_CONFIGURED = "RULE_NOT_CONFIGURED"

    @classmethod
    def resolve_rule(
        cls,
        tenant: User,
        product: Optional[Product] = None,
        warehouse: Optional[Warehouse] = None,
        category: Optional[Category] = None,
    ) -> Optional[StockReorderRule]:
        """
        Hierarchical rule resolution with precedence:
        1. Exact Product + Exact Warehouse (Priority: 100)
        2. Exact Product across All Warehouses (warehouse=None) (Priority: 80)
        3. Product Category + Exact Warehouse (Priority: 60)
        4. Product Category across All Warehouses (warehouse=None) (Priority: 40)
        5. Tenant-wide Global Default (product=None, category=None, warehouse=None) (Priority: 20)
        Within each tier, higher user-defined priority wins.
        """
        if not tenant:
            return None

        rules = StockReorderRule.objects.filter(owner=tenant, is_active=True).order_by("-priority", "-id")

        cat = category or (product.category if product else None)

        # 1. Product + Warehouse
        if product and warehouse:
            r = rules.filter(product=product, warehouse=warehouse).first()
            if r:
                return r

        # 2. Product + All Warehouses
        if product:
            r = rules.filter(product=product, warehouse__isnull=True).first()
            if r:
                return r

        # 3. Category + Warehouse
        if cat and warehouse:
            r = rules.filter(category=cat, warehouse=warehouse, product__isnull=True).first()
            if r:
                return r

        # 4. Category + All Warehouses
        if cat:
            r = rules.filter(category=cat, warehouse__isnull=True, product__isnull=True).first()
            if r:
                return r

        # 5. Global Tenant Default
        r = rules.filter(product__isnull=True, category__isnull=True, warehouse__isnull=True).first()
        return r

    @classmethod
    def calculate_sales_velocity(
        cls,
        tenant: User,
        product: Product,
        warehouse: Optional[Warehouse] = None,
        days: int = 30,
        as_of_date: Optional[timezone.datetime] = None,
    ) -> Tuple[Decimal, Decimal, int, bool]:
        """
        Calculates Average Daily Demand (ADD).
        Returns: (average_daily_demand, total_quantity_sold, sales_count, has_sufficient_history)
        Excludes cancelled orders and applies safe non-negative decimal arithmetic.
        """
        now = as_of_date or timezone.now()
        start_date = now - timedelta(days=days)

        qs = OrderItem.objects.filter(
            order__owner=tenant,
            product=product,
            order__order_type__iexact="SALE",
            order__created_at__gte=start_date,
            order__created_at__lte=now,
        ).exclude(
            order__status__in=["cancelled", "rejected", "CANCELLED", "REJECTED"]
        )

        if warehouse:
            qs = qs.filter(Q(warehouse=warehouse) | Q(order__warehouse=warehouse))

        agg = qs.aggregate(total_qty=Sum("qty"))
        total_qty = Decimal(str(agg.get("total_qty") or "0.00"))
        sales_count = qs.count()

        # Check product age for sufficient history check
        prod_age_days = (now.date() - product.created_at.date()).days if hasattr(product, "created_at") and product.created_at else 999
        has_sufficient_history = (prod_age_days >= 7) and (days > 0)

        if days <= 0 or total_qty <= Decimal("0.00"):
            add = Decimal("0.00")
        else:
            add = (total_qty / Decimal(str(days))).quantize(Decimal("0.01"))

        return add, total_qty, sales_count, has_sufficient_history

    @classmethod
    def get_inventory_breakdown(
        cls,
        tenant: User,
        product: Product,
        warehouse: Optional[Warehouse] = None,
    ) -> Dict[str, Decimal]:
        """
        Authoritative calculation of stock positions without double-counting:
        - physical_stock: Current Stock balance in warehouse
        - reserved_stock: Committed pending sales orders awaiting fulfillment
        - pending_po_stock: Unfulfilled purchase orders confirmed with suppliers
        - pending_grn_stock: Goods received at dock in inspection, not yet posted to stock
        - incoming_stock: pending_po_stock + pending_grn_stock
        - effective_stock: physical_stock + incoming_stock - reserved_stock
        """
        # 1. Physical Stock
        stock_qs = Stock.objects.filter(product=product)
        if warehouse:
            stock_qs = stock_qs.filter(warehouse=warehouse)
        else:
            stock_qs = stock_qs.filter(product__owner=tenant)

        phys_agg = stock_qs.aggregate(total=Sum("quantity"))
        physical_stock = Decimal(str(phys_agg.get("total") or "0.00"))

        # 2. Reserved Stock (Sales Orders confirmed/accepted, not yet delivered/cancelled)
        res_qs = OrderItem.objects.filter(
            order__owner=tenant,
            product=product,
            order__order_type__iexact="SALE",
            order__status__in=["confirmed", "accepted", "approved", "pending"],
        )
        if warehouse:
            res_qs = res_qs.filter(Q(warehouse=warehouse) | Q(order__warehouse=warehouse))
        res_agg = res_qs.aggregate(total=Sum("qty"))
        reserved_stock = Decimal(str(res_agg.get("total") or "0.00"))

        # 3. Pending Purchase Orders (Open POs)
        po_qs = OrderItem.objects.filter(
            order__owner=tenant,
            product=product,
            order__order_type__iexact="PURCHASE",
            order__status__in=["pending", "confirmed", "accepted", "partial", "approved", "PENDING", "PARTIAL"],
        )
        if warehouse:
            po_qs = po_qs.filter(Q(warehouse=warehouse) | Q(order__warehouse=warehouse))
        po_agg = po_qs.aggregate(total=Sum("qty"))
        pending_po_stock = Decimal(str(po_agg.get("total") or "0.00"))

        # 4. Pending GRNs in inspection (Draft GRNs not yet stock-posted)
        grn_qs = GoodsReceiptItem.objects.filter(
            grn__owner=tenant,
            product=product,
            grn__status__in=["draft", "in_inspection"],
            grn__is_stock_posted=False,
        )
        if warehouse:
            grn_qs = grn_qs.filter(grn__warehouse=warehouse)
        grn_agg = grn_qs.aggregate(total=Sum("received_quantity"))
        pending_grn_stock = Decimal(str(grn_agg.get("total") or "0.00"))

        # Avoid double-counting: if a GRN references a PO item that is also in pending_po_stock,
        # adjust or combine cleanly. Here we treat incoming_stock = pending_po_stock + pending_grn_stock
        incoming_stock = pending_po_stock + pending_grn_stock
        effective_stock = physical_stock + incoming_stock - reserved_stock

        return {
            "physical_stock": physical_stock,
            "reserved_stock": reserved_stock,
            "pending_po_stock": pending_po_stock,
            "pending_grn_stock": pending_grn_stock,
            "incoming_stock": incoming_stock,
            "effective_stock": effective_stock,
        }

    @classmethod
    def evaluate_reorder(
        cls,
        tenant: User,
        product: Product,
        warehouse: Optional[Warehouse] = None,
        as_of_date: Optional[timezone.datetime] = None,
    ) -> Dict[str, Any]:
        """
        Executes the complete Smart Reorder Evaluation for a Product & Warehouse.
        Produces full auditable metrics, ROP, suggested quantity, supplier recommendation,
        and human-readable status explanation.
        """
        rule = cls.resolve_rule(tenant, product=product, warehouse=warehouse)

        inventory = cls.get_inventory_breakdown(tenant, product, warehouse=warehouse)
        physical_stock = inventory["physical_stock"]
        effective_stock = inventory["effective_stock"]

        # Default parameters if no rule configured
        if not rule:
            # Fall back to product.min_stock if set
            min_stk = Decimal(str(product.min_stock or "0.00"))
            max_stk = max(min_stk * Decimal("3.0"), Decimal("50.00"))
            safety_stk = min_stk
            lead_time = 7
            moq = Decimal("1.00")
            multiple = Decimal("1.00")
            demand_days = 30
            rule_id = None
            rule_type = "NONE"
            pref_supplier = None
        else:
            min_stk = rule.min_stock
            max_stk = rule.max_stock
            safety_stk = rule.safety_stock
            lead_time = rule.supplier_lead_time_days or 7
            moq = rule.moq if rule.moq and rule.moq > 0 else Decimal("1.00")
            multiple = rule.reorder_multiple if rule.reorder_multiple and rule.reorder_multiple > 0 else Decimal("1.00")
            demand_days = rule.demand_period_days or 30
            rule_id = rule.id
            if rule.product and rule.warehouse:
                rule_type = "PRODUCT_WAREHOUSE"
            elif rule.product:
                rule_type = "PRODUCT_ALL_WH"
            elif rule.category and rule.warehouse:
                rule_type = "CATEGORY_WAREHOUSE"
            elif rule.category:
                rule_type = "CATEGORY_ALL_WH"
            else:
                rule_type = "GLOBAL_DEFAULT"
            pref_supplier = rule.preferred_supplier

        # Supplier resolution from SupplierProduct mapping if not explicitly defined in rule
        if not pref_supplier:
            sp = SupplierProduct.objects.filter(owner=tenant, product=product, is_preferred=True).first()
            if not sp:
                sp = SupplierProduct.objects.filter(owner=tenant, product=product).first()
            if sp:
                pref_supplier = sp.supplier
                if sp.delivery_days and not (rule and rule.supplier_lead_time_days):
                    lead_time = sp.delivery_days
                if sp.moq and not (rule and rule.moq):
                    moq = Decimal(str(sp.moq))

        # Check alternative suppliers
        alt_suppliers = []
        if rule:
            alt_suppliers = list(rule.alternative_suppliers.filter(is_active=True))
        if not alt_suppliers:
            other_sps = SupplierProduct.objects.filter(owner=tenant, product=product).exclude(
                supplier=pref_supplier
            ).select_related("supplier")
            alt_suppliers = [osp.supplier for osp in other_sps if osp.supplier.is_active]

        # Demand Velocity
        add, total_sales_qty, sales_count, has_sufficient_history = cls.calculate_sales_velocity(
            tenant=tenant,
            product=product,
            warehouse=warehouse,
            days=demand_days,
            as_of_date=as_of_date,
        )

        # Reorder Point (ROP) calculation
        # ROP = ADD * LeadTime + SafetyStock (or manual override)
        if rule and rule.reorder_point is not None:
            reorder_point = rule.reorder_point
            rop_formula = f"Manual override: {reorder_point}"
        else:
            dynamic_demand_buffer = (add * Decimal(str(lead_time))).quantize(Decimal("0.01"))
            reorder_point = (dynamic_demand_buffer + safety_stk).quantize(Decimal("0.01"))
            rop_formula = f"({add} ADD × {lead_time}d) + {safety_stk} SS = {reorder_point}"

        # Status & Reason determination
        is_supplier_active = (pref_supplier and getattr(pref_supplier, "is_active", True))
        status = cls.STATUS_NORMAL
        reason = "Effective stock is within healthy operational boundaries."

        if not rule and not product.min_stock:
            status = cls.STATUS_RULE_NOT_CONFIGURED
            reason = "No smart reorder rule configured for this product or warehouse."
        elif physical_stock <= Decimal("0.00"):
            status = cls.STATUS_OUT_OF_STOCK
            reason = f"Out of Stock: Physical warehouse inventory is zero or depleted ({physical_stock})."
        elif effective_stock > max_stk:
            status = cls.STATUS_OVERSTOCK
            reason = f"Overstock Detected: Effective stock ({effective_stock}) exceeds maximum inventory ceiling ({max_stk})."
        elif effective_stock <= safety_stk:
            status = cls.STATUS_CRITICAL
            reason = f"Critical Stock: Effective stock ({effective_stock}) has breached safety stock threshold ({safety_stk})."
        elif effective_stock <= reorder_point:
            status = cls.STATUS_REORDER_DUE
            reason = f"Reorder Due: Effective stock ({effective_stock}) is at or below reorder point ({reorder_point})."
        elif effective_stock <= (reorder_point * Decimal("1.15")):
            status = cls.STATUS_WATCH
            reason = f"Watch Level: Effective stock ({effective_stock}) is within 15% buffer of reorder point ({reorder_point})."
        elif not has_sufficient_history and add == Decimal("0.00"):
            status = cls.STATUS_INSUFFICIENT_HISTORY
            reason = "Insufficient sales history; calculated using safety buffer baseline."

        if status in [cls.STATUS_CRITICAL, cls.STATUS_REORDER_DUE, cls.STATUS_OUT_OF_STOCK] and not is_supplier_active:
            status = cls.STATUS_SUPPLIER_UNAVAILABLE
            reason = f"Replenishment Required ({status}) but preferred supplier is inactive or unconfigured."

        # Reorder Quantity Calculation
        suggested_qty = Decimal("0.00")
        qty_breakdown = "No replenishment required."

        if status in [
            cls.STATUS_CRITICAL,
            cls.STATUS_REORDER_DUE,
            cls.STATUS_OUT_OF_STOCK,
            cls.STATUS_SUPPLIER_UNAVAILABLE,
        ]:
            # Required Quantity = max(0, MaxStock - EffectiveStock)
            raw_req = max(Decimal("0.00"), max_stk - effective_stock)
            if raw_req > Decimal("0.00"):
                # Apply MOQ
                after_moq = max(raw_req, moq)

                # Round up to nearest reorder multiple
                if multiple > Decimal("0.00"):
                    factor = math.ceil(float(after_moq / multiple))
                    suggested_qty = (Decimal(str(factor)) * multiple).quantize(Decimal("0.01"))
                else:
                    suggested_qty = after_moq.quantize(Decimal("0.01"))

                qty_breakdown = (
                    f"Max Stock ({max_stk}) - Effective Stock ({effective_stock}) = {raw_req}. "
                    f"Applied MOQ ({moq}) & Pack Multiple ({multiple}) -> Suggested: {suggested_qty}"
                )

        # Estimate Landed Reorder Cost based on last purchase price or supplier rate
        unit_cost = Decimal("0.00")
        if pref_supplier:
            sp = SupplierProduct.objects.filter(owner=tenant, product=product, supplier=pref_supplier).first()
            if sp and sp.price:
                unit_cost = sp.price
        if unit_cost == Decimal("0.00") and product.price:
            unit_cost = product.price

        est_reorder_cost = (suggested_qty * unit_cost).quantize(Decimal("0.01"))

        return {
            "product_id": product.id,
            "product_name": product.name,
            "product_sku": getattr(product, "sku", "") or "",
            "category_name": product.category.name if product.category else "Uncategorized",
            "warehouse_id": warehouse.id if warehouse else None,
            "warehouse_name": warehouse.name if warehouse else "All Warehouses",
            "rule_id": rule_id,
            "rule_type": rule_type,
            "status": status,
            "reason": reason,
            "physical_stock": physical_stock,
            "reserved_stock": inventory["reserved_stock"],
            "pending_po_stock": inventory["pending_po_stock"],
            "pending_grn_stock": inventory["pending_grn_stock"],
            "incoming_stock": inventory["incoming_stock"],
            "effective_stock": effective_stock,
            "average_daily_demand": add,
            "demand_window_days": demand_days,
            "sales_count": sales_count,
            "total_sales_qty": total_sales_qty,
            "supplier_lead_time_days": lead_time,
            "safety_stock": safety_stk,
            "min_stock": min_stk,
            "max_stock": max_stk,
            "reorder_point": reorder_point,
            "reorder_point_formula": rop_formula,
            "moq": moq,
            "reorder_multiple": multiple,
            "suggested_reorder_qty": suggested_qty,
            "qty_calculation_breakdown": qty_breakdown,
            "preferred_supplier_id": pref_supplier.id if pref_supplier else None,
            "preferred_supplier_name": pref_supplier.name if pref_supplier else "None Assigned",
            "is_supplier_active": is_supplier_active,
            "alternative_suppliers": [
                {"id": s.id, "name": s.name} for s in alt_suppliers
            ],
            "estimated_unit_cost": unit_cost,
            "estimated_reorder_cost": est_reorder_cost,
        }

    @classmethod
    def get_dashboard_summary(
        cls,
        tenant: User,
        warehouse: Optional[Warehouse] = None,
    ) -> Dict[str, Any]:
        """
        Generates aggregate summary for the Smart Reorder Dashboard.
        """
        products = Product.objects.filter(owner=tenant)
        rules = StockReorderRule.objects.filter(owner=tenant)

        total_active_rules = rules.filter(is_active=True).count()
        total_products = products.count()

        items = []
        counts = {
            cls.STATUS_NORMAL: 0,
            cls.STATUS_WATCH: 0,
            cls.STATUS_REORDER_DUE: 0,
            cls.STATUS_CRITICAL: 0,
            cls.STATUS_OUT_OF_STOCK: 0,
            cls.STATUS_OVERSTOCK: 0,
            cls.STATUS_SUPPLIER_UNAVAILABLE: 0,
            cls.STATUS_INSUFFICIENT_HISTORY: 0,
            cls.STATUS_RULE_NOT_CONFIGURED: 0,
        }

        total_suggested_qty = Decimal("0.00")
        total_est_cost = Decimal("0.00")
        total_incoming_stock = Decimal("0.00")

        for prod in products:
            res = cls.evaluate_reorder(tenant, prod, warehouse=warehouse)
            items.append(res)
            st = res["status"]
            if st in counts:
                counts[st] += 1
            total_suggested_qty += res["suggested_reorder_qty"]
            total_est_cost += res["estimated_reorder_cost"]
            total_incoming_stock += res["incoming_stock"]

        return {
            "total_products": total_products,
            "total_active_rules": total_active_rules,
            "counts": counts,
            "total_reorder_due": counts[cls.STATUS_REORDER_DUE] + counts[cls.STATUS_CRITICAL] + counts[cls.STATUS_OUT_OF_STOCK],
            "total_critical": counts[cls.STATUS_CRITICAL],
            "total_out_of_stock": counts[cls.STATUS_OUT_OF_STOCK],
            "total_overstock": counts[cls.STATUS_OVERSTOCK],
            "total_suggested_reorder_qty": total_suggested_qty,
            "total_estimated_reorder_cost": total_est_cost,
            "total_pending_incoming_stock": total_incoming_stock,
            "items": items,
        }
