from __future__ import annotations

import logging
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods, require_POST, require_GET
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.urls import reverse
from django.core.exceptions import ValidationError, PermissionDenied
from django.utils import timezone

from commerce.models import Order, OrderItem, Product, Warehouse
from khataapp.models import Party
from procurement.models import (
    PurchaseRequisition,
    PurchaseRequisitionItem,
    PurchaseRequisitionOrderLink,
    PurchaseOrderAcknowledgment,
    SupplierDeliveryScheduleProposal,
    SupplierClarificationMessage,
    ProcurementApproval,
)
from procurement.purchase_order_service import PurchaseOrderService
from accounts.roles import can_edit

logger = logging.getLogger(__name__)


@login_required
def po_list(request):
    """
    List of Purchase Orders for the tenant with status, supplier, and acknowledgment filters.
    """
    status_filter = request.GET.get("status", "").strip()
    ack_filter = request.GET.get("ack_status", "").strip()
    supplier_filter = request.GET.get("supplier_id", "").strip()
    q = request.GET.get("q", "").strip()

    pos = (
        Order.objects.filter(owner=request.user, order_type="PURCHASE")
        .select_related("party", "warehouse")
        .prefetch_related("acknowledgment", "items")
        .order_by("-id")
    )

    if status_filter:
        pos = pos.filter(status=status_filter)
    if ack_filter:
        pos = pos.filter(acknowledgment__status=ack_filter)
    if supplier_filter and supplier_filter.isdigit():
        pos = pos.filter(party_id=int(supplier_filter))
    if q:
        pos = pos.filter(invoice_number__icontains=q) | pos.filter(party__name__icontains=q)

    metrics = PurchaseOrderService.get_dashboard_po_supplier_metrics(request.user)
    suppliers = Party.objects.filter(owner=request.user, party_type="supplier").order_by("name")

    return render(
        request,
        "procurement/po_list.html",
        {
            "pos": pos[:100],
            "metrics": metrics,
            "suppliers": suppliers,
            "status_filter": status_filter,
            "ack_filter": ack_filter,
            "supplier_filter": supplier_filter,
            "q": q,
        },
    )


@login_required
def po_detail(request, po_id: int):
    """
    Internal ERP view of Purchase Order details, line items, acknowledgment state,
    delivery schedules, and clarification thread.
    """
    po = get_object_or_404(
        Order.objects.select_related("party", "warehouse"),
        id=po_id,
        owner=request.user,
        order_type="PURCHASE",
    )
    items = po.items.select_related("product", "warehouse").all().order_by("id")
    ack, _ = PurchaseOrderAcknowledgment.objects.get_or_create(
        order=po,
        defaults={"status": PurchaseOrderAcknowledgment.AcknowledgmentStatus.PENDING},
    )
    schedules = po.delivery_schedules.all().order_by("proposed_date")
    messages_thread = po.clarification_messages.all().order_by("created_at")
    pending_approval = ProcurementApproval.objects.filter(
        order=po,
        document_type=ProcurementApproval.DocumentType.PURCHASE_ORDER,
        decision=ProcurementApproval.Decision.PENDING,
    ).first()

    requisition_links = PurchaseRequisitionOrderLink.objects.filter(order=po).select_related(
        "requisition", "requisition_item", "requisition_item__product"
    )

    return render(
        request,
        "procurement/po_detail.html",
        {
            "po": po,
            "items": items,
            "acknowledgment": ack,
            "schedules": schedules,
            "messages_thread": messages_thread,
            "pending_approval": pending_approval,
            "requisition_links": requisition_links,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def po_create_from_requisition(request, requisition_id: int):
    """
    Create a formal Purchase Order from an Approved Purchase Requisition.
    Allows allocating specific items and partial quantities to a chosen supplier.
    """
    pr = get_object_or_404(PurchaseRequisition, id=requisition_id, owner=request.user)
    if pr.status != PurchaseRequisition.Status.APPROVED:
        messages.error(request, f"Requisition #{pr.requisition_number} must be in APPROVED status before converting to a Purchase Order.")
        return redirect("procurement:requisition_detail", requisition_id=pr.id)

    pr_items = []
    for item in pr.items.select_related("product", "warehouse").all():
        already_ordered = item.order_links.aggregate(t=models_sum("allocated_quantity"))["t"] or Decimal("0.000")
        remaining = item.requested_quantity - already_ordered
        if remaining > Decimal("0.000"):
            pr_items.append({
                "item": item,
                "already_ordered": already_ordered,
                "remaining": remaining,
            })

    if request.method == "POST":
        supplier_id = request.POST.get("supplier_id", "").strip()
        warehouse_id = request.POST.get("warehouse_id", "").strip() or None
        delivery_date_raw = request.POST.get("expected_delivery_date", "").strip() or None
        notes = request.POST.get("notes", "").strip()

        allocations = []
        selected_item_ids = request.POST.getlist("selected_items")
        for it_id in selected_item_ids:
            if it_id.isdigit():
                qty_str = request.POST.get(f"qty_{it_id}", "0.000")
                price_str = request.POST.get(f"price_{it_id}", "0.00")
                tax_str = request.POST.get(f"tax_{it_id}", "0.00")
                allocations.append({
                    "requisition_item_id": int(it_id),
                    "quantity": qty_str,
                    "price": price_str,
                    "tax_percent": tax_str,
                })

        try:
            if not supplier_id or not supplier_id.isdigit():
                raise ValidationError("Please select a valid supplier.")
            if not allocations:
                raise ValidationError("Please select at least one item line to convert.")

            delivery_date = None
            if delivery_date_raw:
                from django.utils.dateparse import parse_date
                delivery_date = parse_date(delivery_date_raw)

            po = PurchaseOrderService.convert_requisition_to_po(
                owner=request.user,
                user=request.user,
                requisition_id=pr.id,
                supplier_id=int(supplier_id),
                items_allocation=allocations,
                warehouse_id=int(warehouse_id) if warehouse_id else None,
                expected_delivery_date=delivery_date,
                notes=notes,
            )
            messages.success(request, f"Purchase Order {po.invoice_number} created successfully from PR #{pr.requisition_number}.")
            return redirect("procurement:po_detail", po_id=po.id)
        except Exception as e:
            messages.error(request, str(e))

    suppliers = Party.objects.filter(owner=request.user, party_type="supplier").order_by("name")
    warehouses = Warehouse.objects.all().order_by("name")

    return render(
        request,
        "procurement/po_create_from_requisition.html",
        {
            "pr": pr,
            "pr_items": pr_items,
            "suppliers": suppliers,
            "warehouses": warehouses,
        },
    )


@login_required
@require_POST
def po_buyer_clarification(request, po_id: int):
    """
    Internal buyer sends a response or inquiry message on a PO.
    """
    subject = request.POST.get("subject", "").strip()
    message = request.POST.get("message", "").strip()
    try:
        PurchaseOrderService.add_clarification_message(
            order_id=po_id,
            sender_role="buyer",
            message=message,
            subject=subject,
            user=request.user,
        )
        messages.success(request, "Message posted to supplier.")
    except Exception as e:
        messages.error(request, str(e))
    return redirect("procurement:po_detail", po_id=po_id)


@login_required
@require_POST
def po_internal_approval_act(request, po_id: int):
    """
    Procurement manager acts on high-value PO approval (approve/reject).
    """
    action = request.POST.get("action", "").strip()
    comments = request.POST.get("comments", "").strip()

    try:
        if action == "approve":
            PurchaseOrderService.approve_purchase_order(po_id=po_id, approver=request.user, comments=comments)
            messages.success(request, "Purchase Order approved and released for supplier fulfillment.")
        elif action == "reject":
            PurchaseOrderService.reject_purchase_order(po_id=po_id, approver=request.user, comments=comments)
            messages.warning(request, "Purchase Order rejected.")
        else:
            raise ValidationError("Invalid approval action.")
    except Exception as e:
        messages.error(request, str(e))

    return redirect("procurement:po_detail", po_id=po_id)


def models_sum(field_name: str):
    from django.db.models import Sum
    return Sum(field_name)
