from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from commerce.models import Order, OrderItem, Party, Product, Stock, Warehouse
from procurement.models import (
    GoodsReceiptItem,
    GoodsReceiptNote,
    ReplenishmentActivityLog,
    ReplenishmentProposal,
    StockReorderRule,
    SupplierProduct,
)
from procurement.stock_reorder_service import StockReorderService

User = get_user_model()


class RealTimeReplenishmentEngine:
    """
    Step 6: Real-Time Replenishment Engine.
    Event-driven stock monitoring, threshold breach detection, proposal generation,
    deduplication, and automatic shortage resolution.
    Strictly reuses Step 5 StockReorderService for mathematical evaluation.
    """

    @classmethod
    def evaluate_and_sync_product(
        cls,
        tenant: User,
        product: Product,
        warehouse: Optional[Warehouse] = None,
        source_event: str = "stock_event",
        trigger_override: Optional[str] = None,
    ) -> Optional[ReplenishmentProposal]:
        """
        Main entry point for real-time replenishment evaluation of a product.
        Idempotent: Updates an existing open proposal or creates a new proposal if needed.
        Auto-resolves open proposal if effective stock now satisfies thresholds.
        """
        if not tenant or not product:
            return None

        # 1. Authoritative Step 5 Evaluation (Zero Duplicate Math)
        calc = StockReorderService.evaluate_reorder(tenant, product, warehouse=warehouse)
        status = calc["status"]
        suggested_qty = calc["suggested_reorder_qty"]
        effective_stock = calc["effective_stock"]
        reorder_point = calc["reorder_point"]
        safety_stock = calc["safety_stock"]
        physical_stock = calc["physical_stock"]

        # 2. Determine Trigger Condition
        needs_replenishment = status in [
            StockReorderService.STATUS_CRITICAL,
            StockReorderService.STATUS_OUT_OF_STOCK,
            StockReorderService.STATUS_REORDER_DUE,
            StockReorderService.STATUS_SUPPLIER_UNAVAILABLE,
        ]

        # Check existing open proposals for this tenant, product, warehouse
        open_proposal = ReplenishmentProposal.objects.filter(
            owner=tenant,
            product=product,
            warehouse=warehouse,
            is_active=True,
            status__in=[
                ReplenishmentProposal.ProposalStatus.DETECTED,
                ReplenishmentProposal.ProposalStatus.PENDING_REVIEW,
                ReplenishmentProposal.ProposalStatus.READY_FOR_ACTION,
                ReplenishmentProposal.ProposalStatus.ON_HOLD,
            ],
        ).first()

        with transaction.atomic():
            # CASE A: Product needs replenishment
            if needs_replenishment and suggested_qty > Decimal("0.00"):
                trigger = trigger_override or cls._resolve_trigger_condition(status, calc, source_event)
                rule = StockReorderRule.objects.filter(owner=tenant, id=calc["rule_id"]).first() if calc["rule_id"] else None
                pref_sup = Party.objects.filter(owner=tenant, id=calc["preferred_supplier_id"]).first() if calc["preferred_supplier_id"] else None

                if open_proposal:
                    # Idempotent update of existing open proposal
                    qty_changed = (open_proposal.suggested_quantity != suggested_qty)
                    open_proposal.trigger_condition = trigger
                    open_proposal.physical_stock = physical_stock
                    open_proposal.reserved_stock = calc["reserved_stock"]
                    open_proposal.incoming_stock = calc["incoming_stock"]
                    open_proposal.effective_stock = effective_stock
                    open_proposal.reorder_point = reorder_point
                    open_proposal.safety_stock = safety_stock
                    open_proposal.max_stock = calc["max_stock"]
                    open_proposal.suggested_quantity = suggested_qty
                    open_proposal.estimated_unit_cost = calc["estimated_unit_cost"]
                    open_proposal.estimated_total_cost = calc["estimated_reorder_cost"]
                    open_proposal.trigger_reason = calc["reason"]
                    open_proposal.rule = rule
                    open_proposal.preferred_supplier = pref_sup
                    open_proposal.source_event = source_event
                    if status in [StockReorderService.STATUS_CRITICAL, StockReorderService.STATUS_OUT_OF_STOCK] and open_proposal.status == ReplenishmentProposal.ProposalStatus.DETECTED:
                        open_proposal.status = ReplenishmentProposal.ProposalStatus.PENDING_REVIEW
                    open_proposal.save()

                    if qty_changed:
                        ReplenishmentActivityLog.objects.create(
                            owner=tenant,
                            proposal=open_proposal,
                            product=product,
                            warehouse=warehouse,
                            event_type="PROPOSAL_RECALCULATED",
                            severity="INFO",
                            quantity_impact=suggested_qty,
                            description=f"Replenishment quantity updated to {suggested_qty} units due to {source_event}.",
                        )
                    return open_proposal
                else:
                    # Generate new proposal code
                    code = f"PROP-{product.id}-{timezone.now().strftime('%y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
                    prop_status = (
                        ReplenishmentProposal.ProposalStatus.DETECTED
                        if status != StockReorderService.STATUS_CRITICAL
                        else ReplenishmentProposal.ProposalStatus.PENDING_REVIEW
                    )

                    new_proposal = ReplenishmentProposal.objects.create(
                        owner=tenant,
                        product=product,
                        warehouse=warehouse,
                        rule=rule,
                        proposal_code=code,
                        status=prop_status,
                        trigger_condition=trigger,
                        trigger_reason=calc["reason"],
                        physical_stock=physical_stock,
                        reserved_stock=calc["reserved_stock"],
                        incoming_stock=calc["incoming_stock"],
                        effective_stock=effective_stock,
                        reorder_point=reorder_point,
                        safety_stock=safety_stock,
                        max_stock=calc["max_stock"],
                        suggested_quantity=suggested_qty,
                        preferred_supplier=pref_sup,
                        estimated_unit_cost=calc["estimated_unit_cost"],
                        estimated_total_cost=calc["estimated_reorder_cost"],
                        estimated_lead_time_days=calc["supplier_lead_time_days"],
                        source_event=source_event,
                        is_active=True,
                    )

                    sev = "CRITICAL" if status in [StockReorderService.STATUS_CRITICAL, StockReorderService.STATUS_OUT_OF_STOCK] else "WARNING"
                    ReplenishmentActivityLog.objects.create(
                        owner=tenant,
                        proposal=new_proposal,
                        product=product,
                        warehouse=warehouse,
                        event_type="PROPOSAL_CREATED",
                        severity=sev,
                        quantity_impact=suggested_qty,
                        description=f"New replenishment proposal {code} generated. Trigger: {trigger} ({calc['reason']})",
                    )
                    return new_proposal

            # CASE B: Product is now covered (e.g. New PO, GRN, Stock Adjustment covers shortage)
            elif open_proposal and (not needs_replenishment or suggested_qty <= Decimal("0.00")):
                open_proposal.status = ReplenishmentProposal.ProposalStatus.RESOLVED
                open_proposal.is_active = False
                open_proposal.resolved_at = timezone.now()
                open_proposal.resolution_notes = f"Auto-resolved: Effective stock ({effective_stock}) now covers replenishment threshold via {source_event}."
                open_proposal.save()

                ReplenishmentActivityLog.objects.create(
                    owner=tenant,
                    proposal=open_proposal,
                    product=product,
                    warehouse=warehouse,
                    event_type="PROPOSAL_AUTO_RESOLVED",
                    severity="INFO",
                    quantity_impact=open_proposal.suggested_quantity,
                    description=f"Replenishment proposal {open_proposal.proposal_code} resolved. Effective stock ({effective_stock}) restored.",
                )
                return open_proposal

        return None

    @classmethod
    def _resolve_trigger_condition(cls, status: str, calc: Dict[str, Any], source_event: str) -> str:
        evt = source_event.lower()
        if "spike" in evt:
            return ReplenishmentProposal.TriggerCondition.DEMAND_SPIKE
        if "cancel" in evt:
            return ReplenishmentProposal.TriggerCondition.INCOMING_STOCK_CANCELLATION
        if "delay" in evt:
            return ReplenishmentProposal.TriggerCondition.SUPPLIER_DELIVERY_DELAY
        if "reserv" in evt or "commitment" in evt:
            return ReplenishmentProposal.TriggerCondition.RESERVATION_IMPACT
        if "rule" in evt:
            return ReplenishmentProposal.TriggerCondition.RULE_CHANGE

        if status == StockReorderService.STATUS_OUT_OF_STOCK:
            return ReplenishmentProposal.TriggerCondition.OUT_OF_STOCK
        elif status == StockReorderService.STATUS_CRITICAL:
            return ReplenishmentProposal.TriggerCondition.CRITICAL_SAFETY_BREACHED
        return ReplenishmentProposal.TriggerCondition.REORDER_POINT_BREACHED

    @classmethod
    def evaluate_all_products(cls, tenant: User) -> Dict[str, Any]:
        """
        Full scan across all tenant products and warehouses.
        Returns aggregate metrics, active proposal count, and newly created count.
        """
        products = Product.objects.filter(owner=tenant)
        created_count = 0
        updated_count = 0
        resolved_count = 0

        for prod in products:
            res = cls.evaluate_and_sync_product(tenant, prod, source_event="scheduled_evaluation")
            if res:
                if res.status == ReplenishmentProposal.ProposalStatus.RESOLVED:
                    resolved_count += 1
                elif (timezone.now() - res.created_at).total_seconds() < 5:
                    created_count += 1
                else:
                    updated_count += 1

        active_proposals = ReplenishmentProposal.objects.filter(owner=tenant, is_active=True)
        return {
            "total_active_proposals": active_proposals.count(),
            "created_count": created_count,
            "updated_count": updated_count,
            "resolved_count": resolved_count,
            "critical_count": active_proposals.filter(trigger_condition=ReplenishmentProposal.TriggerCondition.CRITICAL_SAFETY_BREACHED).count(),
            "out_of_stock_count": active_proposals.filter(trigger_condition=ReplenishmentProposal.TriggerCondition.OUT_OF_STOCK).count(),
        }

    @classmethod
    def get_dashboard_feed(cls, tenant: User, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Returns recent replenishment activity events for the main dashboard live feed.
        """
        logs = ReplenishmentActivityLog.objects.filter(owner=tenant).select_related(
            "product", "warehouse", "proposal"
        ).order_by("-created_at")[:limit]

        feed = []
        for l in logs:
            feed.append({
                "id": l.id,
                "event_type": l.event_type,
                "severity": l.severity,
                "product_name": l.product.name,
                "product_id": l.product_id,
                "warehouse_name": l.warehouse.name if l.warehouse else "All Warehouses",
                "quantity_impact": str(l.quantity_impact),
                "description": l.description,
                "timestamp": l.created_at.strftime("%H:%M:%S"),
                "proposal_code": l.proposal.proposal_code if l.proposal else "",
                "proposal_id": l.proposal_id,
            })
        return feed
