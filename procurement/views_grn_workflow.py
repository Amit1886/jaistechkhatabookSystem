import json
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseForbidden
from django.utils import timezone
from django.core.exceptions import ValidationError

from commerce.models import Order, OrderItem, Product, Warehouse
from khataapp.models import Party
from procurement.models import (
    GoodsReceiptNote,
    GoodsReceiptItem,
    ProductBatch,
    ThreeWayMatch,
    MatchDiscrepancy,
    PurchaseInvoice,
    PurchaseItem,
)
from procurement.grn_workflow_service import (
    GoodsReceiptWorkflowService,
    ProductBatchService,
    ThreeWayMatchingService,
)


from core.services.business_context import get_owner_from_request


def _get_owner(request):
    return get_owner_from_request(request) or request.user


# ==============================================================================
# 1. GRN DASHBOARD & LIST
# ==============================================================================
@login_required
def grn_list(request):
    owner = _get_owner(request)
    grns = (
        GoodsReceiptNote.objects.select_related("purchase_order", "supplier", "warehouse", "receiving_employee")
        .filter(owner=owner)
        .order_by("-id")
    )
    
    status_filter = request.GET.get("status", "")
    if status_filter:
        grns = grns.filter(status=status_filter)

    search_query = request.GET.get("q", "").strip()
    if search_query:
        grns = grns.filter(
            grn_number__icontains=search_query
        ) | grns.filter(
            challan_number__icontains=search_query
        ) | grns.filter(
            supplier__name__icontains=search_query
        )

    # Metric counts
    total_count = GoodsReceiptNote.objects.filter(owner=owner).count()
    draft_count = GoodsReceiptNote.objects.filter(owner=owner, status=GoodsReceiptNote.Status.DRAFT).count()
    inspected_count = GoodsReceiptNote.objects.filter(owner=owner, status=GoodsReceiptNote.Status.INSPECTED).count()
    accepted_count = GoodsReceiptNote.objects.filter(
        owner=owner,
        status__in=[GoodsReceiptNote.Status.ACCEPTED, GoodsReceiptNote.Status.PARTIALLY_ACCEPTED]
    ).count()

    context = {
        "grns": grns,
        "status_filter": status_filter,
        "search_query": search_query,
        "total_count": total_count,
        "draft_count": draft_count,
        "inspected_count": inspected_count,
        "accepted_count": accepted_count,
    }
    return render(request, "procurement/grn_list.html", context)


# ==============================================================================
# 2. GRN CREATION
# ==============================================================================
@login_required
def grn_create(request):
    owner = _get_owner(request)
    
    # Approved Purchase Orders available for receiving
    purchase_orders = Order.objects.filter(
        owner=owner,
        order_type="PURCHASE",
    ).exclude(status__in=["rejected", "cancelled", "fulfilled"]).order_by("-id")

    selected_po_id = request.GET.get("po_id") or request.POST.get("po_id")
    selected_po = None
    po_items_data = []

    if selected_po_id:
        selected_po = get_object_or_404(Order, id=selected_po_id, owner=owner, order_type="PURCHASE")
        items = OrderItem.objects.select_related("product").filter(order=selected_po)
        for it in items:
            prev_rcv = GoodsReceiptItem.objects.filter(
                grn__purchase_order=selected_po,
                po_item=it,
            ).exclude(grn__status=GoodsReceiptNote.Status.REJECTED).values_list("accepted_quantity", flat=True)
            prev_sum = sum(prev_rcv, Decimal("0.00"))
            remaining = max(Decimal("0.00"), Decimal(str(it.qty)) - prev_sum)
            po_items_data.append({
                "po_item": it,
                "ordered_qty": it.qty,
                "previously_received": prev_sum,
                "remaining_qty": remaining,
            })

    if request.method == "POST":
        po_id = request.POST.get("po_id")
        challan_no = request.POST.get("challan_number", "").strip()
        challan_date_str = request.POST.get("challan_date")
        transporter = request.POST.get("transporter_name", "").strip()
        vehicle_no = request.POST.get("vehicle_number", "").strip()
        lr_no = request.POST.get("lr_number", "").strip()
        
        challan_date = None
        if challan_date_str:
            try:
                challan_date = timezone.datetime.strptime(challan_date_str, "%Y-%m-%d").date()
            except ValueError:
                pass

        items_input = []
        for key, val in request.POST.items():
            if key.startswith("rcv_qty_"):
                po_item_id = int(key.split("rcv_qty_")[1])
                rcv_qty = Decimal(val or "0.00")
                batch_no = request.POST.get(f"batch_no_{po_item_id}", "").strip()
                mfg_date = request.POST.get(f"mfg_date_{po_item_id}") or None
                exp_date = request.POST.get(f"exp_date_{po_item_id}") or None
                remarks = request.POST.get(f"remarks_{po_item_id}", "").strip()

                items_input.append({
                    "po_item_id": po_item_id,
                    "received_quantity": rcv_qty,
                    "batch_number": batch_no,
                    "manufacturing_date": mfg_date,
                    "expiry_date": exp_date,
                    "remarks": remarks,
                })

        try:
            grn = GoodsReceiptWorkflowService.create_grn(
                owner=owner,
                purchase_order_id=int(po_id),
                challan_number=challan_no,
                challan_date=challan_date,
                transporter_name=transporter,
                vehicle_number=vehicle_no,
                lr_number=lr_no,
                receiving_employee=request.user,
                items_data=items_input,
            )
            messages.success(request, f"Goods Receipt Note {grn.grn_number} created in Draft status.")
            return redirect("procurement:grn_detail", grn_id=grn.id)
        except ValidationError as e:
            messages.error(request, str(e.message if hasattr(e, "message") else e))
        except Exception as ex:
            messages.error(request, f"Failed to create GRN: {str(ex)}")

    context = {
        "purchase_orders": purchase_orders,
        "selected_po": selected_po,
        "po_items_data": po_items_data,
    }
    return render(request, "procurement/grn_create.html", context)


# ==============================================================================
# 3. GRN DETAIL
# ==============================================================================
@login_required
def grn_detail(request, grn_id):
    owner = _get_owner(request)
    grn = get_object_or_404(
        GoodsReceiptNote.objects.select_related(
            "purchase_order", "supplier", "warehouse", "receiving_employee", "inspection_employee"
        ),
        id=grn_id,
        owner=owner,
    )
    items = grn.items.select_related("product", "po_item").all()
    batches = ProductBatch.objects.filter(grn=grn, owner=owner)
    matches = ThreeWayMatch.objects.filter(goods_receipt_note=grn, owner=owner)

    context = {
        "grn": grn,
        "items": items,
        "batches": batches,
        "matches": matches,
    }
    return render(request, "procurement/grn_detail.html", context)


# ==============================================================================
# 4. GOODS INSPECTION & QA
# ==============================================================================
@login_required
def grn_inspection(request, grn_id):
    owner = _get_owner(request)
    grn = get_object_or_404(GoodsReceiptNote, id=grn_id, owner=owner)
    items = grn.items.select_related("product", "po_item").all()

    if request.method == "POST":
        notes = request.POST.get("inspection_notes", "").strip()
        inspected_items = []
        for item in items:
            acc = request.POST.get(f"accepted_{item.id}", "0.00")
            rej = request.POST.get(f"rejected_{item.id}", "0.00")
            dmg = request.POST.get(f"damaged_{item.id}", "0.00")
            sht = request.POST.get(f"short_{item.id}", "0.00")
            hld = request.POST.get(f"hold_{item.id}", "0.00")
            batch_no = request.POST.get(f"batch_{item.id}", item.batch_number).strip()
            mfg_date = request.POST.get(f"mfg_{item.id}") or None
            exp_date = request.POST.get(f"exp_{item.id}") or None

            inspected_items.append({
                "item_id": item.id,
                "accepted_quantity": acc,
                "rejected_quantity": rej,
                "damaged_quantity": dmg,
                "short_quantity": sht,
                "hold_quantity": hld,
                "batch_number": batch_no,
                "manufacturing_date": mfg_date,
                "expiry_date": exp_date,
            })

        try:
            grn = GoodsReceiptWorkflowService.record_inspection(
                owner=owner,
                grn_id=grn.id,
                inspection_employee=request.user,
                inspection_notes=notes,
                inspected_items=inspected_items,
            )
            messages.success(request, f"QA Inspection recorded for {grn.grn_number}.")
            return redirect("procurement:grn_detail", grn_id=grn.id)
        except ValidationError as e:
            messages.error(request, str(e.message if hasattr(e, "message") else e))
        except Exception as ex:
            messages.error(request, f"Inspection error: {str(ex)}")

    context = {
        "grn": grn,
        "items": items,
    }
    return render(request, "procurement/grn_inspection.html", context)


# ==============================================================================
# 5. ACCEPT GRN & POST PHYSICAL STOCK
# ==============================================================================
@login_required
def grn_accept(request, grn_id):
    owner = _get_owner(request)
    grn = get_object_or_404(GoodsReceiptNote, id=grn_id, owner=owner)

    if request.method == "POST":
        try:
            grn = GoodsReceiptWorkflowService.accept_grn(
                owner=owner,
                grn_id=grn.id,
                authorized_by=request.user,
            )
            idempotent_hit = bool(getattr(grn, "_idempotent_hit", False))
            if grn.is_stock_posted and not idempotent_hit:
                messages.success(
                    request,
                    f"GRN {grn.grn_number} accepted! Physical Stock IN posted to warehouse {grn.warehouse.name} "
                    f"(No financial GL voucher posted yet — Bill approval happens separately in 3-Way Matching).",
                )
            elif grn.is_stock_posted and idempotent_hit:
                messages.info(
                    request,
                    f"GRN {grn.grn_number} physical stock was already posted earlier to warehouse {grn.warehouse.name} — duplicate entry prevented.",
                )
            else:
                messages.warning(
                    request,
                    f"GRN {grn.grn_number} marked '{grn.get_status_display()}' with zero accepted units — no physical stock was posted.",
                )
        except ValidationError as e:
            msg = ", ".join(e.messages) if hasattr(e, "messages") else str(e)
            messages.error(request, f"{msg} (Safe retry available after fixing the issue.)")
        except Exception:
            messages.error(request, "Physical stock posting failed. No inventory changes were saved — safe to retry.")

    return redirect("procurement:grn_detail", grn_id=grn.id)


# ==============================================================================
# 6. BATCH / LOT DASHBOARD & DETAIL
# ==============================================================================
@login_required
def batch_list(request):
    owner = _get_owner(request)
    batches = (
        ProductBatch.objects.select_related("product", "warehouse", "supplier", "grn")
        .filter(owner=owner)
        .order_by("expiry_date", "-id")
    )

    status_filter = request.GET.get("status", "")
    if status_filter:
        batches = batches.filter(status=status_filter)

    product_filter = request.GET.get("product_id")
    if product_filter:
        batches = batches.filter(product_id=product_filter)

    search_query = request.GET.get("q", "").strip()
    if search_query:
        batches = batches.filter(
            batch_number__icontains=search_query
        ) | batches.filter(
            product__name__icontains=search_query
        )

    products = Product.objects.filter(owner=owner).order_by("name")
    
    total_batches = ProductBatch.objects.filter(owner=owner).count()
    active_batches = ProductBatch.objects.filter(owner=owner, status=ProductBatch.BatchStatus.ACTIVE).count()
    today = timezone.localdate()
    expired_batches = ProductBatch.objects.filter(
        owner=owner, expiry_date__lt=today, available_quantity__gt=0
    ).count()

    context = {
        "batches": batches,
        "products": products,
        "status_filter": status_filter,
        "product_filter": product_filter,
        "search_query": search_query,
        "total_batches": total_batches,
        "active_batches": active_batches,
        "expired_batches": expired_batches,
    }
    return render(request, "procurement/batch_list.html", context)


@login_required
def batch_detail(request, batch_id):
    from procurement.traceability_service import get_batch_traceability

    owner = _get_owner(request)
    traceability = get_batch_traceability(batch_id, owner)
    context = {
        "batch": traceability["batch"],
        "traceability": traceability,
    }
    return render(request, "procurement/batch_detail.html", context)


# ==============================================================================
# 7. THREE-WAY MATCHING DASHBOARD & INITIATION
# ==============================================================================
@login_required
def three_way_match_dashboard(request):
    owner = _get_owner(request)
    matches = (
        ThreeWayMatch.objects.select_related("purchase_order", "goods_receipt_note", "supplier_invoice", "supplier")
        .filter(owner=owner)
        .order_by("-id")
    )

    status_filter = request.GET.get("status", "")
    if status_filter:
        matches = matches.filter(status=status_filter)

    total_matches = ThreeWayMatch.objects.filter(owner=owner).count()
    perfect_matches = ThreeWayMatch.objects.filter(owner=owner, status=ThreeWayMatch.MatchStatus.MATCHED).count()
    exception_statuses = [
        ThreeWayMatch.MatchStatus.QUANTITY_MISMATCH,
        ThreeWayMatch.MatchStatus.PRICE_MISMATCH,
        ThreeWayMatch.MatchStatus.TAX_MISMATCH,
        ThreeWayMatch.MatchStatus.REQUIRES_APPROVAL,
        ThreeWayMatch.MatchStatus.OVER_INVOICED,
        ThreeWayMatch.MatchStatus.OVER_RECEIVED,
        ThreeWayMatch.MatchStatus.DUPLICATE_INVOICE,
    ]
    exceptions_count = ThreeWayMatch.objects.filter(
        owner=owner,
        status__in=exception_statuses,
        is_exception_approved=False,
    ).count()
    posted_count = ThreeWayMatch.objects.filter(owner=owner, is_posted=True).count()

    # Candidate documents for new matching
    eligible_grns = (
        GoodsReceiptNote.objects.select_related("purchase_order", "supplier")
        .filter(
            owner=owner,
            status__in=[GoodsReceiptNote.Status.ACCEPTED, GoodsReceiptNote.Status.PARTIALLY_ACCEPTED],
            is_stock_posted=True,
        )
        .order_by("-id")
    )
    eligible_invoices = (
        PurchaseInvoice.objects.select_related("supplier", "order")
        .filter(owner=owner)
        .order_by("-id")
    )
    tolerance_policy = ThreeWayMatchingService.get_match_tolerance_policy(owner)

    context = {
        "matches": matches,
        "status_filter": status_filter,
        "total_matches": total_matches,
        "perfect_matches": perfect_matches,
        "exceptions_count": exceptions_count,
        "posted_count": posted_count,
        "eligible_grns": eligible_grns,
        "eligible_invoices": eligible_invoices,
        "tolerance_policy": tolerance_policy,
    }
    return render(request, "procurement/three_way_match_dashboard.html", context)


@login_required
def perform_three_way_match(request):
    owner = _get_owner(request)
    if request.method == "POST":
        po_id_raw = (request.POST.get("po_id") or "").strip()
        grn_id_raw = (request.POST.get("grn_id") or "").strip()
        inv_id_raw = (request.POST.get("invoice_id") or "").strip()

        if not (grn_id_raw and inv_id_raw):
            messages.error(request, "PO, GRN, and Supplier Invoice are required to perform 3-way matching.")
            return redirect("procurement:three_way_match_dashboard")

        try:
            grn_id = int(grn_id_raw)
            inv_id = int(inv_id_raw)
            if po_id_raw:
                po_id = int(po_id_raw)
            else:
                grn_obj = GoodsReceiptNote.objects.filter(id=grn_id, owner=owner).only("purchase_order_id").first()
                if not grn_obj:
                    messages.error(request, "Selected GRN was not found for your account.")
                    return redirect("procurement:three_way_match_dashboard")
                po_id = int(grn_obj.purchase_order_id)

            extra_grn_ids = []
            for val in request.POST.getlist("additional_grn_ids"):
                val_s = (val or "").strip()
                if val_s:
                    extra_grn_ids.append(int(val_s))
            csv_extra = (request.POST.get("additional_grn_ids_csv") or "").strip()
            if csv_extra:
                for part in csv_extra.split(","):
                    part_s = part.strip()
                    if part_s:
                        extra_grn_ids.append(int(part_s))
        except (ValueError, TypeError):
            messages.error(request, "Invalid PO, GRN, or Supplier Invoice selection.")
            return redirect("procurement:three_way_match_dashboard")

        try:
            match = ThreeWayMatchingService.perform_match(
                owner=owner,
                purchase_order_id=po_id,
                goods_receipt_id=grn_id,
                supplier_invoice_id=inv_id,
                additional_grn_ids=extra_grn_ids or None,
            )
            messages.success(request, f"Three-Way Match {match.match_code} executed. Result: {match.get_status_display()}.")
            return redirect("procurement:match_detail", match_id=match.id)
        except ValidationError as e:
            msg = ", ".join(e.messages) if hasattr(e, "messages") else str(e)
            messages.error(request, msg)
        except Exception:
            messages.error(request, "Unable to complete 3-way matching for the selected records. Please check PO, GRN, and Bill details.")

    return redirect("procurement:three_way_match_dashboard")


# ==============================================================================
# 8. MATCH DETAIL & EXCEPTION QUEUE
# ==============================================================================
@login_required
def match_detail(request, match_id):
    owner = _get_owner(request)
    match = get_object_or_404(
        ThreeWayMatch.objects.select_related(
            "purchase_order", "goods_receipt_note", "supplier_invoice", "supplier", "resolved_by", "posted_by", "ledger_transaction"
        ),
        id=match_id,
        owner=owner,
    )
    discrepancies = match.discrepancies.select_related("product").all()
    grn_items = match.goods_receipt_note.items.select_related("product").all()
    inv_items = match.supplier_invoice.items.select_related("product").all()
    po_items = match.purchase_order.items.select_related("product").all()
    comparison = ThreeWayMatchingService.build_match_comparison_context(match)

    context = {
        "match": match,
        "discrepancies": discrepancies,
        "grn_items": grn_items,
        "inv_items": inv_items,
        "po_items": po_items,
        "comparison": comparison,
    }
    return render(request, "procurement/match_detail.html", context)


@login_required
def exception_queue(request):
    owner = _get_owner(request)
    mismatches = (
        ThreeWayMatch.objects.select_related("purchase_order", "goods_receipt_note", "supplier_invoice", "supplier")
        .filter(
            owner=owner,
            status__in=[
                ThreeWayMatch.MatchStatus.QUANTITY_MISMATCH,
                ThreeWayMatch.MatchStatus.PRICE_MISMATCH,
                ThreeWayMatch.MatchStatus.TAX_MISMATCH,
                ThreeWayMatch.MatchStatus.REQUIRES_APPROVAL,
                ThreeWayMatch.MatchStatus.OVER_INVOICED,
                ThreeWayMatch.MatchStatus.OVER_RECEIVED,
                ThreeWayMatch.MatchStatus.DUPLICATE_INVOICE,
            ],
            is_exception_approved=False,
        )
        .order_by("-id")
    )

    context = {"mismatches": mismatches}
    return render(request, "procurement/exception_queue.html", context)


@login_required
def resolve_match_exception(request, match_id):
    owner = _get_owner(request)
    match = get_object_or_404(ThreeWayMatch, id=match_id, owner=owner)

    if request.method == "POST":
        notes = request.POST.get("resolution_notes", "").strip()
        try:
            match = ThreeWayMatchingService.resolve_exception(
                owner=owner,
                match_id=match.id,
                authorized_by=request.user,
                resolution_notes=notes,
            )
            messages.success(request, f"Exception for {match.match_code} approved successfully.")
            return redirect("procurement:match_detail", match_id=match.id)
        except ValidationError as e:
            messages.error(request, str(e.message if hasattr(e, "message") else e))
        except Exception as ex:
            messages.error(request, f"Exception approval failed: {str(ex)}")

    return redirect("procurement:match_detail", match_id=match.id)


# ==============================================================================
# 9. AUTHORIZED FINANCIAL POSTING
# ==============================================================================
@login_required
def post_match_financials(request, match_id):
    owner = _get_owner(request)
    match = get_object_or_404(ThreeWayMatch, id=match_id, owner=owner)

    if request.method == "POST":
        try:
            match = ThreeWayMatchingService.approve_and_post_financials(
                owner=owner,
                match_id=match.id,
                authorized_by=request.user,
            )
            idempotent_hit = bool(getattr(match, "_idempotent_hit", False))
            if match.is_posted and match.ledger_transaction_id:
                if idempotent_hit:
                    messages.info(
                        request,
                        f"Financial GL already posted earlier under Voucher #{match.ledger_transaction_id} — duplicate entry prevented (record already posted).",
                    )
                else:
                    messages.success(
                        request,
                        f"Financial GL posting complete! Ledger Voucher #{match.ledger_transaction_id} created for {match.supplier.name} "
                        f"(Physical stock remains owned by GRN — zero duplicate stock entry).",
                    )
            else:
                messages.error(request, "Financial posting did not complete. No General Ledger voucher was created.")
        except ValidationError as e:
            msg = ", ".join(e.messages) if hasattr(e, "messages") else str(e)
            messages.error(request, f"{msg} (Kripya issue fix karke safe retry karein.)")
        except Exception:
            messages.error(request, "Financial GL posting failed. No General Ledger voucher was saved — safe to retry.")

    return redirect("procurement:match_detail", match_id=match.id)


# ==============================================================================
# 10. APPROVAL & POSTING AUDIT HISTORY
# ==============================================================================
@login_required
def posting_history(request):
    owner = _get_owner(request)
    history = (
        ThreeWayMatch.objects.select_related(
            "purchase_order", "goods_receipt_note", "supplier_invoice", "supplier", "posted_by", "ledger_transaction"
        )
        .filter(owner=owner, is_posted=True)
        .order_by("-posted_at")
    )
    context = {"history": history}
    return render(request, "procurement/posting_history.html", context)
