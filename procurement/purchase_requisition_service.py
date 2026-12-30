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

from commerce.models import Product, Warehouse
from core.services.identity_service import CentralIdentityService
from procurement.models import (
    PurchaseRequisition,
    PurchaseRequisitionItem,
    RequisitionApprovalStep,
    ProcurementApproval,
    ReplenishmentProposal,
    SupplierComparisonSnapshot,
)

User = get_user_model()
logger = logging.getLogger(__name__)


class PurchaseRequisitionService:
    """
    Step 8: Authoritative service executing Purchase Requisition (PR) lifecycle:
    Draft Creation -> Item Validation -> Source Ingestion (Replenishment & Supplier Comparison)
    -> Multi-Tier Sequential Approval -> Decision Recording & History.

    Strict Guarantees:
    - Multi-tenant data isolation on owner.
    - CentralIdentityService document numbering (e.g. PR-2026-27-00001).
    - Decimal arithmetic for financial estimations.
    - Segregation of Duties (SoD) - Prevents requester self-approval.
    - Strict boundary: Requisition is internal authorization, NOT a Purchase Order.
    - ZERO inventory mutation, ZERO financial ledger posting.
    """

    @classmethod
    def create_requisition(
        cls,
        *,
        owner: User,
        user: User,
        title: str,
        department: str = "General",
        target_warehouse_id: Optional[int] = None,
        required_by_date: Optional[date] = None,
        priority: str = PurchaseRequisition.Priority.MEDIUM,
        business_justification: str = "",
        items_data: List[Dict[str, Any]],
        source_proposal_id: Optional[int] = None,
        comparison_snapshot_code: Optional[str] = None,
    ) -> PurchaseRequisition:
        """
        Creates a new Purchase Requisition in DRAFT status with validated items.
        """
        if not title or not title.strip():
            title = "Purchase Requisition"

        with transaction.atomic():
            # 1. Document Number Generation via CentralIdentityService
            pr_code = CentralIdentityService.generate_next_code(
                owner=owner,
                doc_type="requisition",
                custom_prefix="PR",
            )

            warehouse = None
            if target_warehouse_id:
                warehouse = Warehouse.objects.filter(id=target_warehouse_id).first()

            proposal = None
            if source_proposal_id:
                proposal = ReplenishmentProposal.objects.filter(id=source_proposal_id, owner=owner).first()
                if not proposal:
                    raise ValidationError("Referenced Replenishment Proposal not found or access denied.")

            snapshot = None
            if comparison_snapshot_code:
                snapshot = SupplierComparisonSnapshot.objects.filter(snapshot_code=comparison_snapshot_code, owner=owner).first()
                if not snapshot:
                    raise ValidationError("Referenced Supplier Comparison Snapshot not found or access denied.")

            # Create Requisition Header
            pr = PurchaseRequisition.objects.create(
                owner=owner,
                requisition_number=pr_code,
                title=title.strip(),
                requested_by=user,
                department=department.strip() or "General",
                target_warehouse=warehouse,
                status=PurchaseRequisition.Status.DRAFT,
                priority=priority,
                required_by_date=required_by_date,
                business_justification=business_justification.strip(),
                source_proposal=proposal,
                comparison_snapshot=snapshot,
                currency="INR",
            )

            # Process Items
            total_est = Decimal("0.00")
            for line_idx, item in enumerate(items_data, start=1):
                prod_id = item.get("product_id")
                if not prod_id:
                    raise ValidationError(f"Line {line_idx}: Product is required.")

                product = Product.objects.filter(id=prod_id, owner=owner).first()
                if not product:
                    raise ValidationError(f"Line {line_idx}: Product #{prod_id} not found or access denied.")

                qty_val = item.get("requested_quantity", "1.000")
                try:
                    qty = Decimal(str(qty_val))
                except Exception:
                    raise ValidationError(f"Line {line_idx}: Invalid quantity.")

                if qty <= Decimal("0.000"):
                    raise ValidationError(f"Line {line_idx}: Requested quantity must be greater than zero.")

                est_unit_cost = Decimal("0.00")
                if item.get("estimated_unit_cost"):
                    try:
                        est_unit_cost = Decimal(str(item["estimated_unit_cost"]))
                    except Exception:
                        est_unit_cost = Decimal("0.00")
                elif snapshot and snapshot.product_id == product.id and snapshot.benchmark_unit_price:
                    est_unit_cost = snapshot.benchmark_unit_price
                elif hasattr(product, "cost_price") and product.cost_price:
                    est_unit_cost = Decimal(str(product.cost_price))
                elif hasattr(product, "price") and product.price:
                    est_unit_cost = Decimal(str(product.price))

                item_wh = warehouse
                if item.get("warehouse_id"):
                    item_wh = Warehouse.objects.filter(id=item["warehouse_id"]).first()

                pr_item = PurchaseRequisitionItem.objects.create(
                    requisition=pr,
                    product=product,
                    product_sku=getattr(product, "sku", "") or f"PROD-{product.id:04d}",
                    description=item.get("description", "") or product.name,
                    requested_quantity=qty,
                    unit_of_measure=item.get("unit_of_measure", "Units") or "Units",
                    warehouse=item_wh,
                    required_by_date=item.get("required_by_date") or required_by_date,
                    estimated_unit_cost=est_unit_cost,
                    replenishment_proposal=proposal if (proposal and proposal.product_id == product.id) else None,
                    comparison_snapshot=snapshot if (snapshot and snapshot.product_id == product.id) else None,
                    notes=item.get("notes", ""),
                )
                total_est += pr_item.estimated_total_cost

            pr.estimated_total_amount = total_est
            pr.save(update_fields=["estimated_total_amount", "updated_at"])

            return pr

    @classmethod
    def submit_requisition(
        cls,
        *,
        owner: User,
        user: User,
        requisition_id: int,
    ) -> PurchaseRequisition:
        """
        Submits a DRAFT or RETURNED requisition into the multi-level approval pipeline.
        Determines approval tiers based on estimated commercial value and configures RequisitionApprovalSteps.
        """
        with transaction.atomic():
            pr = PurchaseRequisition.objects.select_for_update().filter(id=requisition_id, owner=owner).first()
            if not pr:
                raise ValidationError("Purchase Requisition not found.")

            if pr.status not in [PurchaseRequisition.Status.DRAFT, PurchaseRequisition.Status.RETURNED]:
                raise ValidationError(f"Cannot submit requisition in status '{pr.status}'. Only Draft or Returned requisitions can be submitted.")

            if pr.items.count() == 0:
                raise ValidationError("Cannot submit an empty requisition. Add at least one product line.")

            # Recalculate total
            pr.recalculate_estimated_total()

            # Configure Approval Levels based on commercial value
            # Level 1: Department Approval (All requisitions)
            # Level 2: Finance Approval (Requisitions > 50,000 INR)
            # Level 3: Management Approval (Requisitions > 2,50,000 INR)
            RequisitionApprovalStep.objects.filter(requisition=pr).delete()

            total_amount = pr.estimated_total_amount
            steps_config = [
                (1, "Department / Purchasing Head Approval"),
            ]
            if total_amount > Decimal("50000.00"):
                steps_config.append((2, "Finance Controller Approval"))
            if total_amount > Decimal("250000.00"):
                steps_config.append((3, "Executive Management Approval"))

            for lvl, name in steps_config:
                RequisitionApprovalStep.objects.create(
                    requisition=pr,
                    level=lvl,
                    level_name=name,
                    decision=RequisitionApprovalStep.StepDecision.PENDING,
                )

            pr.status = PurchaseRequisition.Status.PENDING_APPROVAL
            pr.current_approval_level = 1
            pr.total_approval_levels = len(steps_config)
            pr.submitted_at = timezone.now()
            pr.save(update_fields=["status", "current_approval_level", "total_approval_levels", "submitted_at", "updated_at"])

            return pr

    @classmethod
    def act_on_approval_step(
        cls,
        *,
        owner: User,
        user: User,
        requisition_id: int,
        decision: str,  # 'approved', 'rejected', 'returned'
        comments: str = "",
    ) -> PurchaseRequisition:
        """
        Executes an approval decision for the current pending tier.
        Enforces Segregation of Duties (SoD) - prevents self-approval.
        """
        with transaction.atomic():
            pr = PurchaseRequisition.objects.select_for_update().filter(id=requisition_id, owner=owner).first()
            if not pr:
                raise ValidationError("Purchase Requisition not found.")

            if pr.status != PurchaseRequisition.Status.PENDING_APPROVAL:
                raise ValidationError(f"Cannot act on requisition in status '{pr.status}'. Requisition is not pending approval.")

            # Segregation of Duties check
            if pr.requested_by_id == user.id and not (user.is_superuser or user.is_staff):
                raise PermissionDenied("Segregation of Duties Violation: You cannot approve your own Purchase Requisition.")

            current_step = (
                RequisitionApprovalStep.objects.select_for_update()
                .filter(requisition=pr, level=pr.current_approval_level, decision=RequisitionApprovalStep.StepDecision.PENDING)
                .first()
            )
            if not current_step:
                raise ValidationError("No pending approval step found for current level.")

            if decision not in [
                RequisitionApprovalStep.StepDecision.APPROVED,
                RequisitionApprovalStep.StepDecision.REJECTED,
                RequisitionApprovalStep.StepDecision.RETURNED,
            ]:
                raise ValidationError(f"Invalid approval decision '{decision}'.")

            current_step.decision = decision
            current_step.actual_approver = user
            current_step.decision_timestamp = timezone.now()
            current_step.comments = comments.strip()
            current_step.save()

            # Record in ProcurementApproval audit log
            ProcurementApproval.objects.create(
                owner=owner,
                document_type=ProcurementApproval.DocumentType.PURCHASE_REQUISITION,
                submitted_by=pr.requested_by,
                approver=user,
                decision=decision,
                decision_timestamp=timezone.now(),
                commercial_total=pr.estimated_total_amount,
                justification_for_selection=pr.business_justification,
                remarks=f"Level {current_step.level} ({current_step.level_name}): {comments}".strip(),
            )

            if decision == RequisitionApprovalStep.StepDecision.APPROVED:
                if pr.current_approval_level < pr.total_approval_levels:
                    # Move to next approval tier
                    pr.current_approval_level += 1
                    pr.save(update_fields=["current_approval_level", "updated_at"])
                else:
                    # Final Level Approved -> Mark Requisition fully APPROVED
                    pr.status = PurchaseRequisition.Status.APPROVED
                    pr.approved_at = timezone.now()
                    pr.save(update_fields=["status", "approved_at", "updated_at"])

            elif decision == RequisitionApprovalStep.StepDecision.REJECTED:
                pr.status = PurchaseRequisition.Status.REJECTED
                pr.rejection_reason = comments.strip() or "Rejected by approver."
                pr.save(update_fields=["status", "rejection_reason", "updated_at"])

            elif decision == RequisitionApprovalStep.StepDecision.RETURNED:
                pr.status = PurchaseRequisition.Status.RETURNED
                pr.rejection_reason = comments.strip() or "Returned for revision."
                pr.save(update_fields=["status", "rejection_reason", "updated_at"])

            return pr

    @classmethod
    def cancel_requisition(
        cls,
        *,
        owner: User,
        user: User,
        requisition_id: int,
        reason: str = "",
    ) -> PurchaseRequisition:
        """
        Cancels a requisition if in DRAFT, RETURNED, or PENDING_APPROVAL status.
        Only the original requester or an administrator can cancel.
        """
        with transaction.atomic():
            pr = PurchaseRequisition.objects.select_for_update().filter(id=requisition_id, owner=owner).first()
            if not pr:
                raise ValidationError("Purchase Requisition not found.")

            if pr.requested_by_id != user.id and not (user.is_superuser or user.is_staff):
                raise PermissionDenied("You can only cancel your own Purchase Requisition.")

            if pr.status in [PurchaseRequisition.Status.APPROVED, PurchaseRequisition.Status.CANCELLED]:
                raise ValidationError(f"Cannot cancel a requisition in '{pr.status}' status.")

            pr.status = PurchaseRequisition.Status.CANCELLED
            pr.rejection_reason = f"Cancelled: {reason.strip()}".strip()
            pr.save(update_fields=["status", "rejection_reason", "updated_at"])

            return pr

    @classmethod
    def get_dashboard_requisition_metrics(cls, user: User) -> Dict[str, Any]:
        """
        Calculates live Purchase Requisition & Approval metrics for the main dashboard.
        Strictly tenant-scoped.
        """
        owner = user
        base_qs = PurchaseRequisition.objects.filter(owner=owner)

        draft_count = base_qs.filter(status=PurchaseRequisition.Status.DRAFT).count()
        pending_count = base_qs.filter(status=PurchaseRequisition.Status.PENDING_APPROVAL).count()
        approved_count = base_qs.filter(status=PurchaseRequisition.Status.APPROVED).count()
        returned_count = base_qs.filter(status=PurchaseRequisition.Status.RETURNED).count()
        rejected_count = base_qs.filter(status=PurchaseRequisition.Status.REJECTED).count()

        # Approval Inbox: Requisitions where status is pending_approval and current user is NOT requester (or superuser)
        inbox_qs = base_qs.filter(status=PurchaseRequisition.Status.PENDING_APPROVAL)
        if not (user.is_superuser or user.is_staff):
            inbox_qs = inbox_qs.exclude(requested_by=user)

        pending_my_approval_count = inbox_qs.count()

        recent_requisitions = []
        for r in base_qs.select_related("requested_by", "target_warehouse").order_by("-created_at")[:5]:
            recent_requisitions.append({
                "id": r.id,
                "requisition_number": r.requisition_number,
                "title": r.title,
                "requested_by_name": r.requested_by.get_full_name() or r.requested_by.username,
                "estimated_total": str(r.estimated_total_amount),
                "status": r.status,
                "status_display": r.get_status_display(),
                "priority": r.priority,
                "items_count": r.items.count(),
                "current_level": r.current_approval_level,
                "total_levels": r.total_approval_levels,
                "created_at": r.created_at.strftime("%Y-%m-%d %H:%M"),
                "url": f"/procurement/requisitions/{r.id}/",
            })

        pending_inbox = []
        for r in inbox_qs.select_related("requested_by", "target_warehouse").order_by("-priority", "-id")[:5]:
            pending_inbox.append({
                "id": r.id,
                "requisition_number": r.requisition_number,
                "title": r.title,
                "requested_by_name": r.requested_by.get_full_name() or r.requested_by.username,
                "estimated_total": str(r.estimated_total_amount),
                "priority": r.priority,
                "current_level": r.current_approval_level,
                "total_levels": r.total_approval_levels,
                "submitted_at": r.submitted_at.strftime("%Y-%m-%d") if r.submitted_at else "",
                "url": f"/procurement/requisitions/{r.id}/",
            })

        return {
            "draft_count": draft_count,
            "pending_approval_count": pending_count,
            "pending_my_approval_count": pending_my_approval_count,
            "approved_count": approved_count,
            "returned_count": returned_count,
            "rejected_count": rejected_count,
            "recent_requisitions": recent_requisitions,
            "pending_inbox": pending_inbox,
        }
