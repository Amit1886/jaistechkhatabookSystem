from __future__ import annotations

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from commerce.models import Product, Warehouse
from procurement.models import (
    ReplenishmentActivityLog,
    ReplenishmentProposal,
    StockReorderRule,
)
from procurement.real_time_replenishment_engine import RealTimeReplenishmentEngine


@login_required
def replenishment_center(request: HttpRequest) -> HttpResponse:
    """
    Main Replenishment Center console listing all active proposals,
    trigger conditions, review controls, and recent activity log.
    """
    tenant = request.user
    status_filter = request.GET.get("status")
    warehouse_id = request.GET.get("warehouse")
    trigger_filter = request.GET.get("trigger")

    proposals_qs = ReplenishmentProposal.objects.filter(owner=tenant).select_related(
        "product", "warehouse", "preferred_supplier", "rule"
    ).order_by("-updated_at")

    if status_filter:
        proposals_qs = proposals_qs.filter(status=status_filter)
    if warehouse_id:
        proposals_qs = proposals_qs.filter(warehouse_id=warehouse_id)
    if trigger_filter:
        proposals_qs = proposals_qs.filter(trigger_condition=trigger_filter)

    active_proposals = ReplenishmentProposal.objects.filter(owner=tenant, is_active=True)
    total_active = active_proposals.count()
    critical_count = active_proposals.filter(trigger_condition=ReplenishmentProposal.TriggerCondition.CRITICAL_SAFETY_BREACHED).count()
    out_of_stock_count = active_proposals.filter(trigger_condition=ReplenishmentProposal.TriggerCondition.OUT_OF_STOCK).count()
    pending_review_count = active_proposals.filter(status=ReplenishmentProposal.ProposalStatus.PENDING_REVIEW).count()

    today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    resolved_today_count = ReplenishmentProposal.objects.filter(
        owner=tenant, status=ReplenishmentProposal.ProposalStatus.RESOLVED, resolved_at__gte=today_start
    ).count()

    warehouses = Warehouse.objects.all()
    recent_logs = ReplenishmentActivityLog.objects.filter(owner=tenant).select_related("product")[:15]

    context = {
        "proposals": proposals_qs[:50],
        "total_active": total_active,
        "critical_count": critical_count,
        "out_of_stock_count": out_of_stock_count,
        "pending_review_count": pending_review_count,
        "resolved_today_count": resolved_today_count,
        "warehouses": warehouses,
        "recent_logs": recent_logs,
        "selected_status": status_filter,
        "selected_warehouse": warehouse_id,
        "selected_trigger": trigger_filter,
    }
    return render(request, "procurement/replenishment_center.html", context)


@login_required
def proposal_detail(request: HttpRequest, proposal_id: int) -> HttpResponse:
    """
    Detailed proposal inspection showing snapshot metrics, rule configuration,
    supplier terms, and full activity log.
    """
    tenant = request.user
    proposal = get_object_or_404(
        ReplenishmentProposal.objects.select_related("product", "warehouse", "preferred_supplier", "rule"),
        owner=tenant,
        id=proposal_id,
    )
    logs = proposal.activity_logs.all().order_by("-created_at")

    context = {
        "proposal": proposal,
        "logs": logs,
    }
    return render(request, "procurement/proposal_detail.html", context)


@login_required
@require_POST
def proposal_update_status(request: HttpRequest, proposal_id: int) -> HttpResponse:
    """
    Update proposal review status (e.g. mark READY_FOR_ACTION, ON_HOLD, DISMISSED).
    """
    tenant = request.user
    proposal = get_object_or_404(ReplenishmentProposal, owner=tenant, id=proposal_id)
    new_status = request.POST.get("status")

    if new_status in ReplenishmentProposal.ProposalStatus.values:
        old_status = proposal.status
        proposal.status = new_status
        if new_status in [ReplenishmentProposal.ProposalStatus.RESOLVED, ReplenishmentProposal.ProposalStatus.DISMISSED]:
            proposal.is_active = False
            proposal.resolved_at = timezone.now()
            proposal.resolved_by = request.user
        proposal.save()

        ReplenishmentActivityLog.objects.create(
            owner=tenant,
            proposal=proposal,
            product=proposal.product,
            warehouse=proposal.warehouse,
            event_type="PROPOSAL_STATUS_CHANGED",
            severity="INFO",
            description=f"Status changed from {old_status} to {new_status} by {request.user.username}.",
        )
        messages.success(request, f"Proposal {proposal.proposal_code} updated to {new_status}.")
    return redirect("procurement:proposal_detail", proposal_id=proposal.id)


@login_required
@require_POST
def trigger_realtime_evaluation(request: HttpRequest) -> HttpResponse:
    """
    Manual trigger to execute an immediate full-scan real-time evaluation across all products.
    """
    tenant = request.user
    res = RealTimeReplenishmentEngine.evaluate_all_products(tenant)
    messages.success(
        request,
        f"Real-time replenishment evaluation complete. Active proposals: {res['total_active_proposals']}, "
        f"Newly created: {res['created_count']}, Updated: {res['updated_count']}."
    )
    return redirect("procurement:replenishment_center")
