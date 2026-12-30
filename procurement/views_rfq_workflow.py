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

from procurement.models import (
    ProcurementRFQ,
    ProcurementRFQItem,
    SupplierQuotation,
    SupplierQuotationItem,
    ProcurementApproval,
    PurchaseDraft,
)
from procurement.procurement_workflow_service import ProcurementWorkflowService
from commerce.models import Product, Warehouse, Order
from khataapp.models import Party

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# 1. RFQ LIST & DETAIL VIEWS
# -----------------------------------------------------------------------------

@login_required
def rfq_list(request):
    """
    List of RFQs for the current tenant.
    """
    status_filter = request.GET.get("status", "").strip()
    q = request.GET.get("q", "").strip()

    rfqs = ProcurementRFQ.objects.filter(owner=request.user).prefetch_related("invited_suppliers", "items")
    if status_filter:
        rfqs = rfqs.filter(status=status_filter)
    if q:
        rfqs = rfqs.filter(rfq_number__icontains=q) | rfqs.filter(title__icontains=q)

    return render(
        request,
        "procurement/rfq_list.html",
        {
            "rfqs": rfqs,
            "status_filter": status_filter,
            "q": q,
            "statuses": ProcurementRFQ.Status.choices,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def rfq_create(request):
    """
    Create a new RFQ with multiple items and invited suppliers.
    """
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        deadline = request.POST.get("deadline_date", "").strip() or None
        warehouse_id = request.POST.get("warehouse_id", "").strip() or None
        terms = request.POST.get("terms", "").strip()
        notes = request.POST.get("notes", "").strip()
        supplier_ids = [int(s) for s in request.POST.getlist("suppliers") if s.isdigit()]

        # Parse items
        items_data = []
        product_ids = request.POST.getlist("product_id[]")
        quantities = request.POST.getlist("quantity[]")
        target_rates = request.POST.getlist("target_rate[]")
        specs = request.POST.getlist("specifications[]")

        for idx, p_id in enumerate(product_ids):
            if p_id and p_id.isdigit():
                qty = quantities[idx] if idx < len(quantities) else "1.000"
                trate = target_rates[idx] if idx < len(target_rates) and target_rates[idx] else None
                sp = specs[idx] if idx < len(specs) else ""
                items_data.append({
                    "product_id": int(p_id),
                    "quantity": qty,
                    "target_rate": trate,
                    "specifications": sp,
                })

        try:
            rfq = ProcurementWorkflowService.create_rfq(
                owner=request.user,
                title=title,
                supplier_ids=supplier_ids,
                items_data=items_data,
                warehouse_id=int(warehouse_id) if warehouse_id else None,
                deadline_date=deadline,
                terms=terms,
                notes=notes,
            )
            messages.success(request, f"RFQ {rfq.rfq_number} created successfully.")
            return redirect("procurement:rfq_detail", rfq_id=rfq.id)
        except Exception as e:
            messages.error(request, f"Failed to create RFQ: {e}")

    suppliers = Party.objects.filter(owner=request.user, party_type="supplier", is_active=True).order_by("name")
    products = Product.objects.filter(owner=request.user).order_by("name")
    warehouses = Warehouse.objects.all().order_by("name")

    return render(
        request,
        "procurement/rfq_create.html",
        {
            "suppliers": suppliers,
            "products": products,
            "warehouses": warehouses,
        },
    )


@login_required
def rfq_detail(request, rfq_id: int):
    """
    Detailed RFQ view showing items, invited suppliers, received quotations, and status actions.
    """
    rfq = get_object_or_404(
        ProcurementRFQ.objects.prefetch_related("items", "items__product", "invited_suppliers", "quotations", "quotations__supplier"),
        id=rfq_id,
        owner=request.user,
    )
    return render(
        request,
        "procurement/rfq_detail.html",
        {
            "rfq": rfq,
        },
    )


# -----------------------------------------------------------------------------
# 2. SUPPLIER QUOTATION ENTRY VIEW
# -----------------------------------------------------------------------------

@login_required
@require_http_methods(["GET", "POST"])
def quotation_entry(request, rfq_id: int):
    """
    Record an inbound commercial quote from an invited supplier for this RFQ.
    """
    rfq = get_object_or_404(
        ProcurementRFQ.objects.prefetch_related("items", "items__product", "invited_suppliers"),
        id=rfq_id,
        owner=request.user,
    )

    if request.method == "POST":
        supplier_id = request.POST.get("supplier_id")
        quote_ref = request.POST.get("quotation_reference", "").strip()
        valid_till = request.POST.get("valid_till", "").strip() or None
        lead_days = int(request.POST.get("delivery_lead_days", 7))
        freight = Decimal(request.POST.get("freight_charges", "0.00") or "0.00")
        payment_terms = request.POST.get("payment_terms", "").strip()
        remarks = request.POST.get("remarks", "").strip()

        items_quoted = []
        for rfq_item in rfq.items.all():
            prefix = f"item_{rfq_item.id}_"
            unit_price_str = request.POST.get(f"{prefix}unit_price", "").strip()
            if unit_price_str:
                qty_str = request.POST.get(f"{prefix}quantity", str(rfq_item.target_quantity))
                tax_str = request.POST.get(f"{prefix}tax_percent", "0.00")
                disc_str = request.POST.get(f"{prefix}discount", "0.00")
                moq_val = int(request.POST.get(f"{prefix}moq", 1) or 1)
                items_quoted.append({
                    "rfq_item_id": rfq_item.id,
                    "quoted_quantity": Decimal(qty_str),
                    "unit_price": Decimal(unit_price_str),
                    "tax_percent": Decimal(tax_str or "0.00"),
                    "discount_amount": Decimal(disc_str or "0.00"),
                    "moq": moq_val,
                    "delivery_lead_days": lead_days,
                })

        try:
            quote = ProcurementWorkflowService.record_supplier_quotation(
                owner=request.user,
                rfq_id=rfq.id,
                supplier_id=int(supplier_id),
                quotation_reference=quote_ref,
                valid_till=valid_till,
                delivery_lead_days=lead_days,
                payment_terms=payment_terms,
                freight_charges=freight,
                items_quoted=items_quoted,
                remarks=remarks,
            )
            messages.success(request, f"Quotation from {quote.supplier.name} recorded successfully (Total: ₹{quote.total_amount}).")
            return redirect("procurement:rfq_comparison", rfq_id=rfq.id)
        except Exception as e:
            messages.error(request, f"Failed to record quotation: {e}")

    suppliers = rfq.invited_suppliers.all()
    return render(
        request,
        "procurement/quotation_entry.html",
        {
            "rfq": rfq,
            "suppliers": suppliers,
        },
    )


# -----------------------------------------------------------------------------
# 3. SIDE-BY-SIDE QUOTATION COMPARISON & APPROVAL SUBMISSION
# -----------------------------------------------------------------------------

@login_required
def quotation_comparison(request, rfq_id: int):
    """
    Authoritative side-by-side commercial comparison statement matrix.
    """
    rfq = get_object_or_404(ProcurementRFQ, id=rfq_id, owner=request.user)
    comparison_data = ProcurementWorkflowService.get_comparative_statement(
        owner=request.user,
        rfq_id=rfq.id,
    )

    approvals = ProcurementApproval.objects.filter(rfq=rfq, owner=request.user).order_by("-id")

    return render(
        request,
        "procurement/quotation_comparison.html",
        {
            "rfq": rfq,
            "comparison": comparison_data,
            "approvals": approvals,
        },
    )


@login_required
@require_POST
def submit_quote_approval(request, rfq_id: int):
    """
    Submit a selected quotation from comparative statement for approval.
    """
    quotation_id = request.POST.get("quotation_id")
    justification = request.POST.get("justification", "").strip()

    try:
        approval = ProcurementWorkflowService.submit_for_approval(
            owner=request.user,
            user=request.user,
            quotation_id=int(quotation_id),
            justification=justification,
        )
        messages.success(request, f"Quotation submitted for approval (Approval #{approval.id}).")
    except Exception as e:
        messages.error(request, f"Approval submission error: {e}")

    return redirect("procurement:rfq_comparison", rfq_id=rfq_id)


# -----------------------------------------------------------------------------
# 4. APPROVAL QUEUE & DECISION ACTION
# -----------------------------------------------------------------------------

@login_required
def approval_queue(request):
    """
    Queue of procurement approval requests for this tenant.
    """
    status_filter = request.GET.get("decision", "pending").strip()
    approvals = ProcurementApproval.objects.filter(owner=request.user).select_related(
        "rfq", "selected_quotation", "selected_quotation__supplier", "submitted_by", "approver"
    )
    if status_filter and status_filter != "all":
        approvals = approvals.filter(decision=status_filter)

    return render(
        request,
        "procurement/approval_queue.html",
        {
            "approvals": approvals,
            "decision_filter": status_filter,
            "decisions": ProcurementApproval.Decision.choices,
        },
    )


@login_required
@require_POST
def act_approval(request, approval_id: int):
    """
    Approve, reject, or return an approval request with SoD enforcement.
    """
    decision = request.POST.get("decision")
    remarks = request.POST.get("remarks", "").strip()

    try:
        approval = ProcurementWorkflowService.act_on_approval(
            owner=request.user,
            user=request.user,
            approval_id=approval_id,
            decision=decision,
            remarks=remarks,
        )
        messages.success(request, f"Approval #{approval.id} marked as {approval.decision.upper()}.")
    except PermissionDenied as pe:
        messages.error(request, f"Permission Denied: {pe}")
    except Exception as e:
        messages.error(request, f"Action failed: {e}")

    return redirect(request.META.get("HTTP_REFERER") or reverse("procurement:approval_queue"))


# -----------------------------------------------------------------------------
# 5. PO CREATION FROM APPROVED QUOTATION
# -----------------------------------------------------------------------------

@login_required
@require_POST
def convert_to_po(request, quotation_id: int):
    """
    Converts an APPROVED/SELECTED quotation into a formal Purchase Order.
    """
    quote = get_object_or_404(SupplierQuotation, id=quotation_id, owner=request.user)

    try:
        po = ProcurementWorkflowService.create_po_from_approved_quotation(
            owner=request.user,
            user=request.user,
            quotation_id=quote.id,
        )
        messages.success(request, f"Purchase Order {po.invoice_number or '#' + str(po.id)} created successfully.")
        return redirect("commerce:order_detail", pk=po.id)
    except Exception as e:
        messages.error(request, f"PO conversion failed: {e}")
        return redirect("procurement:rfq_comparison", rfq_id=quote.rfq_id)
