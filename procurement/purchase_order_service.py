from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Dict, List, Optional
from datetime import date

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from commerce.models import Order, OrderItem, Product, Warehouse
from khataapp.models import Party
from core.services.identity_service import CentralIdentityService
from procurement.models import (
    PurchaseRequisition,
    PurchaseRequisitionItem,
    PurchaseRequisitionOrderLink,
    PurchaseOrderAcknowledgment,
    SupplierDeliveryScheduleProposal,
    SupplierClarificationMessage,
    ProcurementApproval,
)
from portal.models import PortalUser

User = get_user_model()
logger = logging.getLogger(__name__)


class PurchaseOrderService:
    """
    Step 9: Authoritative service executing Purchase Order (PO) lifecycle & Supplier Portal integration:
    - Conversion of Approved Purchase Requisitions into formal Orders (order_type="PURCHASE").
    - Partial fulfillment & multi-supplier allocation tracking via PurchaseRequisitionOrderLink.
    - CentralIdentityService document numbering (ORD-YYYY-YY-XXXXX or PO-XXXXX).
    - Multi-tier internal PO approval workflows (SoD enforcement).
    - Supplier publication & acknowledgment handling (ACCEPT, CLARIFICATION, DECLINE).
    - Supplier delivery schedules and clarification messaging threads.
    - Strict guarantees: ZERO inventory mutations, ZERO financial ledger postings.
    """

    APPROVAL_TIER_1_THRESHOLD = Decimal("50000.00")
    APPROVAL_TIER_2_THRESHOLD = Decimal("250000.00")

    @classmethod
    def convert_requisition_to_po(
        cls,
        *,
        owner: User,
        user: User,
        requisition_id: int,
        supplier_id: int,
        items_allocation: List[Dict[str, Any]],
        warehouse_id: Optional[int] = None,
        expected_delivery_date: Optional[date] = None,
        notes: str = "",
    ) -> Order:
        """
        Converts allocated items from an APPROVED PurchaseRequisition into a formal Purchase Order.
        Tracks line-level partial quantities via PurchaseRequisitionOrderLink.
        Does NOT post to ledger or mutate inventory.
        """
        with transaction.atomic():
            pr = (
                PurchaseRequisition.objects.select_for_update()
                .filter(id=requisition_id, owner=owner)
                .first()
            )
            if not pr:
                raise ValidationError("Purchase Requisition not found.")

            if pr.status != PurchaseRequisition.Status.APPROVED:
                raise ValidationError(
                    f"Cannot create Purchase Order: Requisition {pr.requisition_number} is in '{pr.status}' status, but must be APPROVED."
                )

            supplier = Party.objects.filter(id=supplier_id, owner=owner, party_type="supplier").first()
            if not supplier:
                raise ValidationError("Invalid supplier selected for Purchase Order.")

            dest_warehouse = None
            if warehouse_id:
                dest_warehouse = Warehouse.objects.filter(id=warehouse_id).first()
            if not dest_warehouse:
                dest_warehouse = pr.target_warehouse

            if not items_allocation:
                raise ValidationError("At least one requisition item must be selected for conversion.")

            # Allocate PO Code via CentralIdentityService
            po_number = CentralIdentityService.generate_next_code(
                owner=owner,
                doc_type="order",
                custom_prefix="ORD",
            )

            # Create Purchase Order header
            po = Order.objects.create(
                owner=owner,
                placed_by="user",
                party=supplier,
                warehouse=dest_warehouse,
                order_type="PURCHASE",
                status="pending",
                invoice_number=po_number,
                payment_due_date=expected_delivery_date or pr.required_by_date or (
                    timezone.localdate() + timezone.timedelta(days=supplier.credit_period or 30)
                ),
                notes=f"Converted from Requisition {pr.requisition_number}.\n{notes}".strip(),
                discount_amount=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
            )

            total_allocated_tax = Decimal("0.00")
            for alloc in items_allocation:
                pr_item_id = alloc.get("requisition_item_id")
                pr_item = (
                    PurchaseRequisitionItem.objects.select_for_update()
                    .filter(id=pr_item_id, requisition=pr)
                    .first()
                )
                if not pr_item:
                    raise ValidationError(f"Requisition item #{pr_item_id} does not belong to requisition {pr.requisition_number}.")

                convert_qty = Decimal(str(alloc.get("quantity", "0.000")))
                if convert_qty <= Decimal("0.000"):
                    raise ValidationError("Allocated quantity must be strictly greater than zero.")

                # Calculate already ordered quantity
                already_ordered = (
                    pr_item.order_links.aggregate(t=Sum("allocated_quantity"))["t"]
                    or Decimal("0.000")
                )
                remaining_qty = pr_item.requested_quantity - already_ordered

                if convert_qty > remaining_qty:
                    raise ValidationError(
                        f"Requested quantity {convert_qty} exceeds remaining unfulfilled quantity {remaining_qty} for item {pr_item.product.name}."
                    )

                unit_price = Decimal(str(alloc.get("price", pr_item.estimated_unit_cost or "0.00")))
                tax_pct = Decimal(str(alloc.get("tax_percent", "0.00")))
                line_tax = (convert_qty * unit_price * tax_pct / Decimal("100.00")).quantize(Decimal("0.01"))
                total_allocated_tax += line_tax

                target_wh = pr_item.warehouse or dest_warehouse

                order_item = OrderItem.objects.create(
                    order=po,
                    product=pr_item.product,
                    qty=convert_qty,
                    price=unit_price,
                    tax_percent=tax_pct,
                    warehouse=target_wh,
                )

                # Record link
                PurchaseRequisitionOrderLink.objects.create(
                    requisition=pr,
                    requisition_item=pr_item,
                    order=po,
                    order_item=order_item,
                    allocated_quantity=convert_qty,
                )

            po.tax_amount = total_allocated_tax
            po.due_amount = po.total_amount()
            po.save(update_fields=["tax_amount", "due_amount"])

            # Initialize Supplier Acknowledgment
            PurchaseOrderAcknowledgment.objects.get_or_create(
                order=po,
                defaults={"status": PurchaseOrderAcknowledgment.AcknowledgmentStatus.PENDING},
            )

            # Check if internal approval is required
            cls._evaluate_po_approval_requirements(po, user=user)

            return po

    @classmethod
    def create_manual_po(
        cls,
        *,
        owner: User,
        user: User,
        supplier_id: int,
        items_data: List[Dict[str, Any]],
        warehouse_id: Optional[int] = None,
        expected_delivery_date: Optional[date] = None,
        notes: str = "",
    ) -> Order:
        """
        Creates a direct/manual Purchase Order without an upstream requisition.
        """
        with transaction.atomic():
            supplier = Party.objects.filter(id=supplier_id, owner=owner, party_type="supplier").first()
            if not supplier:
                raise ValidationError("Invalid supplier selected for Purchase Order.")

            dest_warehouse = None
            if warehouse_id:
                dest_warehouse = Warehouse.objects.filter(id=warehouse_id).first()

            if not items_data:
                raise ValidationError("At least one line item is required for a Purchase Order.")

            po_number = CentralIdentityService.generate_next_code(
                owner=owner,
                doc_type="order",
                custom_prefix="ORD",
            )

            po = Order.objects.create(
                owner=owner,
                placed_by="user",
                party=supplier,
                warehouse=dest_warehouse,
                order_type="PURCHASE",
                status="pending",
                invoice_number=po_number,
                payment_due_date=expected_delivery_date or (
                    timezone.localdate() + timezone.timedelta(days=supplier.credit_period or 30)
                ),
                notes=notes,
                discount_amount=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
            )

            total_tax = Decimal("0.00")
            for item in items_data:
                prod = Product.objects.filter(id=item.get("product_id"), owner=owner).first()
                if not prod:
                    raise ValidationError(f"Product #{item.get('product_id')} not found or unauthorized.")

                qty = Decimal(str(item.get("quantity", "1.000")))
                if qty <= Decimal("0.000"):
                    raise ValidationError("Line item quantity must be strictly greater than zero.")

                price = Decimal(str(item.get("price", "0.00")))
                tax_pct = Decimal(str(item.get("tax_percent", "0.00")))
                line_tax = (qty * price * tax_pct / Decimal("100.00")).quantize(Decimal("0.01"))
                total_tax += line_tax

                OrderItem.objects.create(
                    order=po,
                    product=prod,
                    qty=qty,
                    price=price,
                    tax_percent=tax_pct,
                    warehouse=dest_warehouse,
                )

            po.tax_amount = total_tax
            po.due_amount = po.total_amount()
            po.save(update_fields=["tax_amount", "due_amount"])

            # Initialize Supplier Acknowledgment
            PurchaseOrderAcknowledgment.objects.get_or_create(
                order=po,
                defaults={"status": PurchaseOrderAcknowledgment.AcknowledgmentStatus.PENDING},
            )

            cls._evaluate_po_approval_requirements(po, user=user)

            return po

    @classmethod
    def _evaluate_po_approval_requirements(cls, po: Order, user: User):
        """
        Evaluates whether a Purchase Order requires managerial approval.
        If total exceeds threshold, creates pending ProcurementApproval records.
        """
        po_total = po.total_amount()
        if po_total >= cls.APPROVAL_TIER_1_THRESHOLD:
            ProcurementApproval.objects.create(
                owner=po.owner,
                document_type=ProcurementApproval.DocumentType.PURCHASE_ORDER,
                order=po,
                submitted_by=user,
                decision=ProcurementApproval.Decision.PENDING,
                commercial_total=po_total,
                approval_threshold=cls.APPROVAL_TIER_1_THRESHOLD,
                remarks=f"Automated approval required: PO total ₹{po_total} exceeds threshold ₹{cls.APPROVAL_TIER_1_THRESHOLD}.",
            )

    @classmethod
    def approve_purchase_order(
        cls,
        *,
        po_id: int,
        approver: User,
        comments: str = "",
    ) -> ProcurementApproval:
        """
        Approves a high-value Purchase Order enforcing Segregation of Duties.
        """
        with transaction.atomic():
            approval = ProcurementApproval.objects.select_for_update().filter(
                order_id=po_id,
                document_type=ProcurementApproval.DocumentType.PURCHASE_ORDER,
                decision=ProcurementApproval.Decision.PENDING,
            ).first()

            if not approval:
                raise ValidationError("No pending approval found for this Purchase Order.")

            po = approval.order
            if not po:
                raise ValidationError("Purchase Order not found.")

            if approval.submitted_by_id == approver.id and not approver.is_superuser:
                raise PermissionDenied("Segregation of Duties: Order creator cannot approve their own Purchase Order.")

            approval.decision = ProcurementApproval.Decision.APPROVED
            approval.approver = approver
            approval.remarks = comments
            approval.decision_timestamp = timezone.now()
            approval.save()

            return approval

    @classmethod
    def reject_purchase_order(
        cls,
        *,
        po_id: int,
        approver: User,
        comments: str = "",
    ) -> ProcurementApproval:
        """
        Rejects a high-value Purchase Order.
        """
        with transaction.atomic():
            approval = ProcurementApproval.objects.select_for_update().filter(
                order_id=po_id,
                document_type=ProcurementApproval.DocumentType.PURCHASE_ORDER,
                decision=ProcurementApproval.Decision.PENDING,
            ).first()

            if not approval:
                raise ValidationError("No pending approval found for this Purchase Order.")

            po = approval.order
            if not po:
                raise ValidationError("Purchase Order not found.")

            approval.decision = ProcurementApproval.Decision.REJECTED
            approval.approver = approver
            approval.remarks = comments
            approval.decision_timestamp = timezone.now()
            approval.save()

            po.status = "rejected"
            po.save(update_fields=["status"])

            return approval

    # =========================================================================
    # SUPPLIER PORTAL INTERACTIONS
    # =========================================================================

    @classmethod
    def supplier_acknowledge_po(
        cls,
        *,
        order_id: int,
        portal_user: PortalUser,
        decision: str,
        notes: str = "",
        promised_delivery_date: Optional[date] = None,
    ) -> PurchaseOrderAcknowledgment:
        """
        Executes external supplier acknowledgment from the portal.
        Decisions: 'accepted', 'clarification_requested', 'declined'.
        """
        decision = (decision or "").strip().lower()
        valid_decisions = {
            "accepted": PurchaseOrderAcknowledgment.AcknowledgmentStatus.ACCEPTED,
            "clarification_requested": PurchaseOrderAcknowledgment.AcknowledgmentStatus.CLARIFICATION,
            "declined": PurchaseOrderAcknowledgment.AcknowledgmentStatus.DECLINED,
        }
        if decision not in valid_decisions:
            raise ValidationError(f"Invalid acknowledgment decision '{decision}'. Must be one of {list(valid_decisions.keys())}.")

        with transaction.atomic():
            order = (
                Order.objects.select_for_update()
                .filter(
                    id=order_id,
                    owner=portal_user.owner,
                    party=portal_user.party,
                    order_type="PURCHASE",
                )
                .first()
            )
            if not order:
                raise ValidationError("Purchase Order not found or unauthorized for this supplier.")

            # Check if internal approval is blocking
            pending_appr = ProcurementApproval.objects.filter(
                order=order,
                document_type=ProcurementApproval.DocumentType.PURCHASE_ORDER,
                decision=ProcurementApproval.Decision.PENDING,
            ).exists()
            if pending_appr:
                raise ValidationError("This Purchase Order is currently under internal review and not yet available for acknowledgment.")

            ack, _ = PurchaseOrderAcknowledgment.objects.get_or_create(
                order=order,
                defaults={"status": PurchaseOrderAcknowledgment.AcknowledgmentStatus.PENDING},
            )

            target_status = valid_decisions[decision]
            ack.status = target_status
            ack.acknowledged_by = portal_user
            ack.acknowledged_at = timezone.now()
            ack.supplier_notes = notes
            if promised_delivery_date:
                ack.promised_delivery_date = promised_delivery_date
            ack.save()

            if target_status == PurchaseOrderAcknowledgment.AcknowledgmentStatus.ACCEPTED:
                order.status = "accepted"
                order.save(update_fields=["status"])
            elif target_status == PurchaseOrderAcknowledgment.AcknowledgmentStatus.DECLINED:
                order.status = "rejected"
                order.save(update_fields=["status"])

            return ack

    @classmethod
    def supplier_propose_delivery_schedule(
        cls,
        *,
        order_id: int,
        portal_user: PortalUser,
        schedules: List[Dict[str, Any]],
    ) -> List[SupplierDeliveryScheduleProposal]:
        """
        Saves proposed delivery schedules from the supplier.
        """
        with transaction.atomic():
            order = Order.objects.filter(
                id=order_id,
                owner=portal_user.owner,
                party=portal_user.party,
                order_type="PURCHASE",
            ).first()
            if not order:
                raise ValidationError("Purchase Order not found or unauthorized for this supplier.")

            created_schedules = []
            for item in schedules:
                p_date = item.get("date")
                p_qty = Decimal(str(item.get("quantity", "0.000")))
                p_label = str(item.get("label", "")).strip()

                if not p_date:
                    raise ValidationError("Delivery milestone date is required.")
                if p_qty <= Decimal("0.000"):
                    raise ValidationError("Proposed quantity must be greater than zero.")

                sched = SupplierDeliveryScheduleProposal.objects.create(
                    order=order,
                    proposed_date=p_date,
                    proposed_quantity=p_qty,
                    milestone_label=p_label,
                    status=SupplierDeliveryScheduleProposal.Status.PROPOSED,
                )
                created_schedules.append(sched)

            return created_schedules

    @classmethod
    def add_clarification_message(
        cls,
        *,
        order_id: int,
        sender_role: str,
        message: str,
        subject: str = "",
        user: Optional[User] = None,
        portal_user: Optional[PortalUser] = None,
    ) -> SupplierClarificationMessage:
        """
        Appends a clarification message on a Purchase Order.
        """
        message = (message or "").strip()
        if not message:
            raise ValidationError("Clarification message cannot be empty.")

        with transaction.atomic():
            if sender_role == "supplier":
                if not portal_user:
                    raise ValidationError("Portal user required for supplier clarification.")
                order = Order.objects.filter(
                    id=order_id,
                    owner=portal_user.owner,
                    party=portal_user.party,
                    order_type="PURCHASE",
                ).first()
                if not order:
                    raise ValidationError("Purchase Order not found or unauthorized.")

                msg = SupplierClarificationMessage.objects.create(
                    order=order,
                    sender_portal_user=portal_user,
                    sender_role=SupplierClarificationMessage.SenderRole.SUPPLIER,
                    subject=subject,
                    message=message,
                )
                # Update acknowledgment status if pending
                ack = PurchaseOrderAcknowledgment.objects.filter(order=order).first()
                if ack and ack.status == PurchaseOrderAcknowledgment.AcknowledgmentStatus.PENDING:
                    ack.status = PurchaseOrderAcknowledgment.AcknowledgmentStatus.CLARIFICATION
                    ack.save(update_fields=["status", "updated_at"])

            elif sender_role == "buyer":
                if not user:
                    raise ValidationError("ERP User required for buyer clarification.")
                order = Order.objects.filter(id=order_id, owner=user, order_type="PURCHASE").first()
                if not order:
                    raise ValidationError("Purchase Order not found.")

                msg = SupplierClarificationMessage.objects.create(
                    order=order,
                    sender_user=user,
                    sender_role=SupplierClarificationMessage.SenderRole.BUYER,
                    subject=subject,
                    message=message,
                )
            else:
                raise ValidationError("Invalid sender role.")

            return msg

    # =========================================================================
    # DASHBOARD TELEMETRY & METRICS
    # =========================================================================

    @classmethod
    def get_dashboard_po_supplier_metrics(cls, owner: User) -> Dict[str, Any]:
        """
        Aggregates live KPIs for the Master Dashboard:
        - Draft POs
        - Pending Manager Approval
        - Awaiting Supplier Acknowledgment
        - Clarification Inquiries
        - Accepted / Confirmed POs
        - Recent Purchase Orders List
        """
        try:
            pos = Order.objects.filter(owner=owner, order_type="PURCHASE")

            total_pos = pos.count()

            pending_approval_count = ProcurementApproval.objects.filter(
                owner=owner,
                document_type=ProcurementApproval.DocumentType.PURCHASE_ORDER,
                decision=ProcurementApproval.Decision.PENDING,
            ).count()

            draft_count = pos.filter(status="pending").exclude(
                procurement_approvals__decision=ProcurementApproval.Decision.PENDING
            ).count()

            awaiting_ack_count = pos.filter(
                acknowledgment__status=PurchaseOrderAcknowledgment.AcknowledgmentStatus.PENDING
            ).count()

            clarification_count = pos.filter(
                acknowledgment__status=PurchaseOrderAcknowledgment.AcknowledgmentStatus.CLARIFICATION
            ).count()

            accepted_count = pos.filter(
                Q(status="accepted") |
                Q(acknowledgment__status=PurchaseOrderAcknowledgment.AcknowledgmentStatus.ACCEPTED)
            ).distinct().count()

            recent_pos = []
            for p in pos.select_related("party", "warehouse").prefetch_related("acknowledgment").order_by("-id")[:8]:
                ack = getattr(p, "acknowledgment", None)
                recent_pos.append({
                    "id": p.id,
                    "po_number": p.invoice_number or f"PO-{p.id}",
                    "party_name": p.party.name if p.party else "Unknown",
                    "party_id": p.party_id,
                    "warehouse_name": p.warehouse.name if p.warehouse else "Default",
                    "status": p.status,
                    "total_amount": str(p.due_amount or p.total_amount()),
                    "created_at": p.created_at.strftime("%Y-%m-%d %H:%M") if p.created_at else "",
                    "ack_status": ack.status if ack else "pending",
                    "ack_status_display": ack.get_status_display() if ack else "Pending",
                })

            return {
                "total_pos": total_pos,
                "draft_count": draft_count,
                "pending_approval_count": pending_approval_count,
                "awaiting_acknowledgment_count": awaiting_ack_count,
                "clarification_count": clarification_count,
                "accepted_count": accepted_count,
                "recent_pos": recent_pos,
            }
        except Exception as e:
            logger.exception("Failed to aggregate PO supplier metrics: %s", e)
            return {
                "total_pos": 0,
                "draft_count": 0,
                "pending_approval_count": 0,
                "awaiting_acknowledgment_count": 0,
                "clarification_count": 0,
                "accepted_count": 0,
                "recent_pos": [],
            }
