from __future__ import annotations

import json
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from commerce.models import Product, Warehouse
from procurement.models import (
    PurchaseRequisition,
    PurchaseRequisitionItem,
    RequisitionApprovalStep,
    ReplenishmentProposal,
    SupplierComparisonSnapshot,
)
from procurement.purchase_requisition_service import PurchaseRequisitionService


@login_required
@require_GET
def requisition_list(request: HttpRequest) -> HttpResponse:
    """
    List all Purchase Requisitions for the current tenant.
    Supports status, priority, and date filtering.
    """
    owner = request.user
    status_filter = request.GET.get("status", "").strip()
    priority_filter = request.GET.get("priority", "").strip()

    qs = PurchaseRequisition.objects.filter(owner=owner).select_related(
        "requested_by", "target_warehouse"
    ).prefetch_related("items").order_by("-id")

    if status_filter and status_filter != "all":
        qs = qs.filter(status=status_filter)
    if priority_filter and priority_filter != "all":
        qs = qs.filter(priority=priority_filter)

    return render(
        request,
        "procurement/requisition_list.html",
        {
            "requisitions": qs,
            "status_filter": status_filter,
            "priority_filter": priority_filter,
            "statuses": PurchaseRequisition.Status.choices,
            "priorities": PurchaseRequisition.Priority.choices,
        },
    )


@login_required
def requisition_create(request: HttpRequest) -> HttpResponse:
    """
    Create a new Purchase Requisition (supports manual and pre-filled from Replenishment / Comparison).
    """
    owner = request.user
    proposal_id = request.GET.get("proposal_id")
    snapshot_code = request.GET.get("snapshot_code")

    prefill_proposal = None
    if proposal_id:
        prefill_proposal = ReplenishmentProposal.objects.filter(id=proposal_id, owner=owner).first()

    prefill_snapshot = None
    if snapshot_code:
        prefill_snapshot = SupplierComparisonSnapshot.objects.filter(snapshot_code=snapshot_code, owner=owner).first()

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        department = request.POST.get("department", "General").strip()
        warehouse_id = request.POST.get("warehouse_id")
        priority = request.POST.get("priority", PurchaseRequisition.Priority.MEDIUM)
        required_by_date = request.POST.get("required_by_date") or None
        justification = request.POST.get("business_justification", "").strip()

        # Parse Items JSON from frontend or form fields
        items_json = request.POST.get("items_json")
        items_data = []
        if items_json:
            try:
                items_data = json.loads(items_json)
            except Exception:
                items_data = []

        if not items_data:
            # Fallback to single product fields if submitted via standard inputs
            prod_id = request.POST.get("product_id")
            if prod_id:
                items_data.append({
                    "product_id": int(prod_id),
                    "requested_quantity": request.POST.get("requested_quantity", "1.000"),
                    "estimated_unit_cost": request.POST.get("estimated_unit_cost", "0.00"),
                    "unit_of_measure": request.POST.get("unit_of_measure", "Units"),
                    "warehouse_id": warehouse_id,
                    "notes": request.POST.get("notes", ""),
                })

        try:
            pr = PurchaseRequisitionService.create_requisition(
                owner=owner,
                user=request.user,
                title=title,
                department=department,
                target_warehouse_id=int(warehouse_id) if warehouse_id else None,
                required_by_date=required_by_date,
                priority=priority,
                business_justification=justification,
                items_data=items_data,
                source_proposal_id=int(proposal_id) if proposal_id else None,
                comparison_snapshot_code=snapshot_code,
            )
            messages.success(request, f"Purchase Requisition {pr.requisition_number} created successfully as Draft.")
            return redirect("procurement:requisition_detail", requisition_id=pr.id)
        except (ValidationError, PermissionDenied) as e:
            messages.error(request, str(e))
        except Exception as ex:
            messages.error(request, f"Requisition creation failed: {ex}")

    products = Product.objects.filter(owner=owner).order_by("name")[:100]
    warehouses = Warehouse.objects.all().order_by("name")

    return render(
        request,
        "procurement/requisition_create.html",
        {
            "products": products,
            "warehouses": warehouses,
            "prefill_proposal": prefill_proposal,
            "prefill_snapshot": prefill_snapshot,
            "priorities": PurchaseRequisition.Priority.choices,
        },
    )


@login_required
@require_GET
def requisition_detail(request: HttpRequest, requisition_id: int) -> HttpResponse:
    """
    Detailed view of a Purchase Requisition, showing items, approval steps, source links, and audit timeline.
    """
    pr = get_object_or_404(
        PurchaseRequisition.objects.select_related(
            "requested_by", "target_warehouse", "source_proposal", "comparison_snapshot"
        ).prefetch_related("items", "items__product", "approval_steps"),
        id=requisition_id,
        owner=request.user,
    )

    can_submit = (pr.status in [PurchaseRequisition.Status.DRAFT, PurchaseRequisition.Status.RETURNED])
    can_cancel = (pr.status in [PurchaseRequisition.Status.DRAFT, PurchaseRequisition.Status.RETURNED, PurchaseRequisition.Status.PENDING_APPROVAL]) and (pr.requested_by_id == request.user.id or request.user.is_superuser)

    # Check if current user can approve current step
    can_approve = False
    current_step = None
    if pr.status == PurchaseRequisition.Status.PENDING_APPROVAL:
        current_step = pr.approval_steps.filter(level=pr.current_approval_level, decision=RequisitionApprovalStep.StepDecision.PENDING).first()
        if current_step:
            # SoD: requester cannot approve unless superadmin
            if pr.requested_by_id != request.user.id or request.user.is_superuser or request.user.is_staff:
                can_approve = True

    return render(
        request,
        "procurement/requisition_detail.html",
        {
            "requisition": pr,
            "items": pr.items.all(),
            "approval_steps": pr.approval_steps.all(),
            "current_step": current_step,
            "can_submit": can_submit,
            "can_cancel": can_cancel,
            "can_approve": can_approve,
        },
    )


@login_required
@require_POST
def requisition_submit(request: HttpRequest, requisition_id: int) -> HttpResponse:
    """
    Submits draft or returned requisition for approval.
    """
    try:
        pr = PurchaseRequisitionService.submit_requisition(
            owner=request.user,
            user=request.user,
            requisition_id=requisition_id,
        )
        messages.success(request, f"Requisition {pr.requisition_number} submitted for Level 1 Approval.")
    except (ValidationError, PermissionDenied) as e:
        messages.error(request, str(e))
    except Exception as ex:
        messages.error(request, f"Submission failed: {ex}")

    return redirect("procurement:requisition_detail", requisition_id=requisition_id)


@login_required
@require_POST
def requisition_act_approval(request: HttpRequest, requisition_id: int) -> HttpResponse:
    """
    Approve, reject, or return requisition for revision at current active level.
    """
    decision = request.POST.get("decision", "").strip().lower()
    comments = request.POST.get("comments", "").strip()

    try:
        pr = PurchaseRequisitionService.act_on_approval_step(
            owner=request.user,
            user=request.user,
            requisition_id=requisition_id,
            decision=decision,
            comments=comments,
        )
        messages.success(request, f"Requisition {pr.requisition_number} status updated to {pr.get_status_display()}.")
    except (ValidationError, PermissionDenied) as e:
        messages.error(request, str(e))
    except Exception as ex:
        messages.error(request, f"Action failed: {ex}")

    return redirect("procurement:requisition_detail", requisition_id=requisition_id)


@login_required
@require_POST
def requisition_cancel(request: HttpRequest, requisition_id: int) -> HttpResponse:
    """
    Cancels a requisition in draft or pending state.
    """
    reason = request.POST.get("reason", "").strip()
    try:
        pr = PurchaseRequisitionService.cancel_requisition(
            owner=request.user,
            user=request.user,
            requisition_id=requisition_id,
            reason=reason,
        )
        messages.info(request, f"Requisition {pr.requisition_number} has been cancelled.")
    except (ValidationError, PermissionDenied) as e:
        messages.error(request, str(e))
    except Exception as ex:
        messages.error(request, f"Cancellation failed: {ex}")

    return redirect("procurement:requisition_detail", requisition_id=requisition_id)


@login_required
@require_GET
def approval_inbox(request: HttpRequest) -> HttpResponse:
    """
    Approval inbox displaying requisitions pending action by current user or managers.
    """
    owner = request.user
    inbox_qs = PurchaseRequisition.objects.filter(
        owner=owner, status=PurchaseRequisition.Status.PENDING_APPROVAL
    ).select_related("requested_by", "target_warehouse").prefetch_related("items", "approval_steps")

    # SoD: Non-superusers do not see their own submitted PRs in their action inbox
    if not (request.user.is_superuser or request.user.is_staff):
        inbox_qs = inbox_qs.exclude(requested_by=request.user)

    return render(
        request,
        "procurement/requisition_approval_inbox.html",
        {
            "pending_requisitions": inbox_qs,
        },
    )


@login_required
@require_GET
def api_dashboard_requisition_metrics(request: HttpRequest) -> JsonResponse:
    """
    Lightweight JSON endpoint providing live Step 8 Requisition metrics for polling or AJAX widgets.
    """
    metrics = PurchaseRequisitionService.get_dashboard_requisition_metrics(request.user)
    return JsonResponse({"success": True, "metrics": metrics})
