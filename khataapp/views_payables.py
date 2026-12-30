"""
Supplier Payables, Multi-Mode Disbursements, Payment Allocation, History & Reporting Views.
"""

from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal
from django.core.exceptions import PermissionDenied
from core.access_policy import evaluate_page_access
from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Sum, Count, Q
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from bank_import.models import BankAccount
from commerce.models import Order
from khataapp.models import (
    Party,
    SupplierPayment,
    SupplierAdvanceAdjustment,
    SupplierAdvanceRefund,
    PaymentCommitment,
    SupplierPaymentReminderLog,
)
from khataapp.services.advanced_supplier_payment_service import (
    AdvancedSupplierPaymentService,
    quantize_money,
)


@login_required
def payables_dashboard(request: HttpRequest) -> HttpResponse:
    """Executive Accounts Payable & Supplier Disbursements Dashboard."""
    date_filter = request.GET.get("date_filter", "this_month")
    custom_start_str = request.GET.get("start_date")
    custom_end_str = request.GET.get("end_date")

    custom_start = parse_date(custom_start_str) if custom_start_str else None
    custom_end = parse_date(custom_end_str) if custom_end_str else None

    data = AdvancedSupplierPaymentService.get_payables_dashboard_data(
        user=request.user,
        date_filter=date_filter,
        custom_start=custom_start,
        custom_end=custom_end,
    )

    return render(request, "khataapp/payables/dashboard.html", {
        "data": data,
        "date_filter": date_filter,
        "page_title": "Supplier Payables & Disbursements Dashboard",
    })


@login_required
def supplier_bill_detail(request: HttpRequest, order_id: int) -> HttpResponse:
    """Detailed view for a specific Purchase Order/Bill."""
    order = get_object_or_404(
        Order.objects.select_related("party").prefetch_related("items__product"),
        id=order_id,
        owner=request.user,
        order_type="PURCHASE"
    )

    payments = SupplierPayment.objects.filter(order=order).select_related("bank_account", "approved_by").order_by("-payment_date", "-id")
    total_paid = sum((p.amount for p in payments if p.status == "completed"), Decimal("0.00"))
    total_bill = quantize_money(order.total_amount())
    current_due = max(Decimal("0.00"), total_bill - total_paid)

    # Connected bank accounts for user
    bank_accounts = BankAccount.objects.filter(connection__owner=request.user, is_active=True).select_related("connection__bank")

    return render(request, "khataapp/payables/bill_detail.html", {
        "order": order,
        "total_bill": total_bill,
        "total_paid": total_paid,
        "current_due": current_due,
        "payments": payments,
        "bank_accounts": bank_accounts,
        "page_title": f"Purchase Bill #{order.id} - {order.party.name}",
    })


@login_required
def payment_entry_view(request: HttpRequest) -> HttpResponse:
    """
    Unified Payment Entry view supporting:
    - Single Bill Payment
    - Split-Mode Payment
    - Multi-Bill Allocation
    """
    user = request.user
    supplier_id = request.GET.get("supplier_id")
    selected_order_id = request.GET.get("order_id")

    suppliers = Party.objects.filter(owner=user, party_type="supplier", is_active=True).order_by("name")
    bank_accounts = BankAccount.objects.filter(connection__owner=user, is_active=True).select_related("connection__bank")

    selected_supplier = None
    unpaid_orders = []

    if supplier_id:
        selected_supplier = get_object_or_404(Party, id=supplier_id, owner=user, party_type="supplier")
        unpaid_orders = Order.objects.filter(party=selected_supplier, order_type="PURCHASE", due_amount__gt=0).order_by("payment_due_date")
    elif selected_order_id:
        target_order = get_object_or_404(Order, id=selected_order_id, owner=user, order_type="PURCHASE")
        selected_supplier = target_order.party
        unpaid_orders = Order.objects.filter(party=selected_supplier, order_type="PURCHASE", due_amount__gt=0).order_by("payment_due_date")

    if request.method == "POST":
        payment_flow = request.POST.get("payment_flow", "single") # single, split, multi

        try:
            if payment_flow == "single":
                order_id = request.POST.get("order_id")
                order = get_object_or_404(Order, id=order_id, owner=user, order_type="PURCHASE")
                amount = Decimal(request.POST.get("amount", "0"))
                mode = request.POST.get("payment_mode", "cash")
                reference = request.POST.get("reference")
                utr = request.POST.get("utr_number")
                bank_acc_id = request.POST.get("bank_account")
                bank_acc = BankAccount.objects.filter(id=bank_acc_id, connection__owner=user).first() if bank_acc_id else None
                pay_date = parse_date(request.POST.get("payment_date")) if request.POST.get("payment_date") else None
                notes = request.POST.get("notes")
                cheque_d = parse_date(request.POST.get("cheque_date")) if request.POST.get("cheque_date") else None
                cheque_stat = request.POST.get("cheque_clearing_status", "pending") if mode == "cheque" else "cleared"

                payment = AdvancedSupplierPaymentService.process_single_payment(
                    order=order,
                    amount=amount,
                    payment_mode=mode,
                    reference=reference,
                    utr_number=utr,
                    bank_account=bank_acc,
                    cheque_date=cheque_d,
                    cheque_clearing_status=cheque_stat,
                    notes=notes,
                    payment_date=pay_date,
                    receipt_file=request.FILES.get("receipt_file"),
                )
                messages.success(request, f"Successfully recorded payment of ₹{payment.amount} for PO #{order.id}.")
                return redirect("khataapp:supplier_bill_detail", order_id=order.id)

            elif payment_flow == "split":
                order_id = request.POST.get("order_id")
                order = get_object_or_404(Order, id=order_id, owner=user, order_type="PURCHASE")
                notes = request.POST.get("notes")
                pay_date = parse_date(request.POST.get("payment_date")) if request.POST.get("payment_date") else None

                # Collect splits
                splits = []
                modes = request.POST.getlist("split_mode[]")
                amounts = request.POST.getlist("split_amount[]")
                refs = request.POST.getlist("split_ref[]")
                utrs = request.POST.getlist("split_utr[]")

                for i in range(len(amounts)):
                    if amounts[i] and Decimal(amounts[i]) > 0:
                        splits.append({
                            "payment_mode": modes[i] if i < len(modes) else "cash",
                            "amount": Decimal(amounts[i]),
                            "reference": refs[i] if i < len(refs) else "",
                            "utr_number": utrs[i] if i < len(utrs) else "",
                        })

                created_splits = AdvancedSupplierPaymentService.process_split_payment(
                    order=order,
                    splits=splits,
                    notes=notes,
                    payment_date=pay_date,
                )
                messages.success(request, f"Split payment recorded successfully across {len(created_splits)} modes for PO #{order.id}.")
                return redirect("khataapp:supplier_bill_detail", order_id=order.id)

            elif payment_flow == "multi":
                if not selected_supplier:
                    selected_sup_id = request.POST.get("supplier_id")
                    selected_supplier = get_object_or_404(Party, id=selected_sup_id, owner=user, party_type="supplier")

                mode = request.POST.get("payment_mode", "bank")
                reference = request.POST.get("reference")
                utr = request.POST.get("utr_number")
                pay_date = parse_date(request.POST.get("payment_date")) if request.POST.get("payment_date") else None
                notes = request.POST.get("notes")

                order_ids = request.POST.getlist("alloc_order_id[]")
                alloc_amounts = request.POST.getlist("alloc_amount[]")

                allocations = []
                for i in range(len(order_ids)):
                    if i < len(alloc_amounts) and alloc_amounts[i] and Decimal(alloc_amounts[i]) > 0:
                        allocations.append({
                            "order_id": int(order_ids[i]),
                            "amount": Decimal(alloc_amounts[i]),
                        })

                created_allocs = AdvancedSupplierPaymentService.process_multiple_bill_allocation(
                    supplier=selected_supplier,
                    allocations=allocations,
                    payment_mode=mode,
                    reference=reference,
                    utr_number=utr,
                    payment_date=pay_date,
                    notes=notes,
                )
                messages.success(request, f"Multi-bill disbursement of ₹{sum(p.amount for p in created_allocs)} allocated across {len(created_allocs)} bills.")
                return redirect("khataapp:supplier_payment_history")

        except Exception as exc:
            messages.error(request, f"Payment execution error: {str(exc)}")

    return render(request, "khataapp/payables/payment_entry.html", {
        "suppliers": suppliers,
        "selected_supplier": selected_supplier,
        "unpaid_orders": unpaid_orders,
        "selected_order_id": int(selected_order_id) if selected_order_id else None,
        "bank_accounts": bank_accounts,
        "page_title": "Record Supplier Payment",
    })


@login_required
def payment_history_view(request: HttpRequest) -> HttpResponse:
    """Searchable, filterable Supplier Payment History with receipt inspection."""
    user = request.user
    supplier_id = request.GET.get("supplier_id")
    mode = request.GET.get("mode")
    status = request.GET.get("status")
    start_date_str = request.GET.get("start_date")
    end_date_str = request.GET.get("end_date")
    search = request.GET.get("q", "").strip()

    qs = SupplierPayment.objects.filter(supplier__owner=user).select_related("supplier", "order", "bank_account", "approved_by")

    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)
    if mode:
        qs = qs.filter(payment_mode=mode)
    if status:
        qs = qs.filter(status=status)
    if start_date_str:
        sd = parse_date(start_date_str)
        if sd:
            qs = qs.filter(payment_date__gte=sd)
    if end_date_str:
        ed = parse_date(end_date_str)
        if ed:
            qs = qs.filter(payment_date__lte=ed)
    if search:
        qs = qs.filter(
            Q(reference__icontains=search) |
            Q(utr_number__icontains=search) |
            Q(supplier__name__icontains=search) |
            Q(order__invoice_number__icontains=search)
        )

    qs = qs.order_by("-payment_date", "-id")

    paginator = Paginator(qs, 25)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    suppliers = Party.objects.filter(owner=user, party_type="supplier", is_active=True).order_by("name")

    return render(request, "khataapp/payables/payment_history.html", {
        "page_obj": page_obj,
        "suppliers": suppliers,
        "selected_supplier_id": int(supplier_id) if supplier_id else None,
        "selected_mode": mode,
        "selected_status": status,
        "search": search,
        "start_date": start_date_str,
        "end_date": end_date_str,
        "page_title": "Supplier Payment History & Vouchers",
    })


@login_required
def payment_receipt_view(request: HttpRequest, payment_id: int) -> HttpResponse:
    """Printable / modal payment receipt."""
    payment = get_object_or_404(
        SupplierPayment.objects.select_related("supplier", "order", "bank_account", "approved_by"),
        id=payment_id,
        supplier__owner=request.user
    )
    from printer_config.models import PrintDocumentType
    from printer_config.services.document_resolver import DocumentTemplateRenderer, DocumentTemplateResolver

    resolved_template = DocumentTemplateResolver.resolve(
        document_category=PrintDocumentType.PAYMENT_RECEIPT,
        user=request.user,
    )
    context = {
        "payment": payment,
        "party": payment.supplier,
        "document_category": PrintDocumentType.PAYMENT_RECEIPT,
        "document_number": f"PAY-{payment.id}",
        "total": payment.amount,
        "resolved_template": resolved_template,
    }
    rendered_html = DocumentTemplateRenderer.render(
        template_obj=resolved_template,
        fallback_template="khataapp/payables/receipt_modal.html",
        context=context,
    )
    if (request.GET.get("format") or "").lower() == "pdf":
        from commerce.views import render_html_to_pdf_bytes

        pdf_bytes = render_html_to_pdf_bytes(rendered_html)
        if not pdf_bytes:
            return HttpResponse("PDF renderer unavailable", status=501, content_type="text/plain")
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="payment_receipt_{payment.id}.pdf"'
        return resp
    return HttpResponse(rendered_html)


@login_required
def supplier_outstanding_ledger_view(request: HttpRequest, supplier_id: int) -> HttpResponse:
    """Supplier Running Balance Statement / Accounts Payable Ledger."""
    supplier = get_object_or_404(Party, id=supplier_id, owner=request.user, party_type="supplier")
    start_str = request.GET.get("start_date")
    end_str = request.GET.get("end_date")

    start_date = parse_date(start_str) if start_str else None
    end_date = parse_date(end_str) if end_str else None

    statement = AdvancedSupplierPaymentService.get_supplier_outstanding_statement(
        supplier=supplier,
        start_date=start_date,
        end_date=end_date,
    )

    return render(request, "khataapp/payables/supplier_ledger.html", {
        "statement": statement,
        "supplier": supplier,
        "start_date": start_str,
        "end_date": end_str,
        "page_title": f"Supplier Outstanding Ledger - {supplier.name}",
    })


@login_required
def payment_commitments_view(request: HttpRequest) -> HttpResponse:
    """Payment calendar & scheduled commitments."""
    user = request.user
    today = timezone.now().date()

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create":
            order_id = request.POST.get("order_id")
            order = get_object_or_404(Order, id=order_id, owner=user, order_type="PURCHASE")
            amt = Decimal(request.POST.get("planned_amount", "0"))
            c_date = parse_date(request.POST.get("commitment_date"))
            mode = request.POST.get("payment_mode", "bank")
            notes = request.POST.get("notes", "")

            PaymentCommitment.objects.create(
                owner=user,
                supplier=order.party,
                order=order,
                planned_amount=amt,
                commitment_date=c_date,
                payment_mode=mode,
                status="scheduled",
                notes=notes,
            )
            messages.success(request, f"Scheduled commitment of ₹{amt} for {order.party.name} on {c_date}.")
            return redirect("khataapp:supplier_commitments")

        elif action == "cancel":
            cid = request.POST.get("commitment_id")
            c = get_object_or_404(PaymentCommitment, id=cid, owner=user)
            c.status = "cancelled"
            c.save(update_fields=["status"])
            messages.info(request, "Commitment cancelled.")
            return redirect("khataapp:supplier_commitments")

    commitments = PaymentCommitment.objects.filter(owner=user).select_related("supplier", "order").order_by("commitment_date")
    unpaid_orders = Order.objects.filter(owner=user, order_type="PURCHASE", due_amount__gt=0).select_related("party")

    return render(request, "khataapp/payables/commitments.html", {
        "commitments": commitments,
        "unpaid_orders": unpaid_orders,
        "today": today,
        "page_title": "Payment Commitments & Calendar",
    })


@login_required
@require_POST
def trigger_due_reminders(request: HttpRequest) -> JsonResponse:
    """Trigger automated check and dispatch of upcoming/overdue purchase reminders."""
    force = request.POST.get("force", "").lower() in ("true", "1")
    result = AdvancedSupplierPaymentService.dispatch_due_payment_reminders(
        user=request.user,
        force=force,
    )
    count = result["sent"]
    retried = result["retried"]
    skipped = result["skipped"]
    return JsonResponse({
        "status": "success",
        "reminders_dispatched": count,
        "retried": retried,
        "skipped": skipped,
        "message": f"{count} supplier payment reminders generated (Retried: {retried}, Skipped: {skipped}).",
        "result": result,
    })


@login_required
@require_POST
def reverse_payment_view(request: HttpRequest, payment_id: int) -> HttpResponse:
    """Reverses an existing completed payment."""
    payment = get_object_or_404(
        SupplierPayment.objects.select_related("supplier", "order"),
        id=payment_id,
        supplier__owner=request.user
    )
    reason = request.POST.get("reason", "Manual reversal by user")
    try:
        AdvancedSupplierPaymentService.reverse_supplier_payment(payment, user=request.user, reason=reason)
        messages.success(request, f"Payment #{payment.id} of ₹{payment.amount} reversed successfully. Bill due balance restored.")
    except Exception as exc:
        messages.error(request, f"Error reversing payment: {str(exc)}")

    return redirect("khataapp:supplier_bill_detail", order_id=payment.order.id)


@login_required
def export_supplier_reports_csv(request: HttpRequest) -> HttpResponse:
    """Export Supplier Payables reports in CSV format."""
    report_type = request.GET.get("type", "outstanding") # outstanding, payments, ledger
    user = request.user

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="supplier_{report_type}_{timezone.now().strftime("%Y%m%d")}.csv"'
    writer = csv.writer(response)

    if report_type == "outstanding":
        writer.writerow(["PO Number", "Supplier", "Invoice Number", "Bill Date", "Due Date", "Total Amount", "Paid Amount", "Due Amount", "Status"])
        orders = Order.objects.filter(owner=user, order_type="PURCHASE", due_amount__gt=0).select_related("party")
        for o in orders:
            paid = quantize_money(o.total_amount()) - quantize_money(o.due_amount)
            writer.writerow([
                o.id,
                o.party.name if o.party else "",
                o.invoice_number or "",
                o.created_at.strftime("%Y-%m-%d"),
                o.payment_due_date.strftime("%Y-%m-%d") if o.payment_due_date else "",
                quantize_money(o.total_amount()),
                paid,
                quantize_money(o.due_amount),
                o.status,
            ])

    elif report_type == "payments":
        writer.writerow(["Payment ID", "Supplier", "PO ID", "Date", "Mode", "Amount", "Reference / Cheque", "UTR Number", "Bank Account", "Status"])
        payments = SupplierPayment.objects.filter(supplier__owner=user).select_related("supplier", "bank_account").order_by("-payment_date")
        for p in payments:
            writer.writerow([
                p.id,
                p.supplier.name,
                p.order_id,
                p.payment_date.strftime("%Y-%m-%d"),
                p.get_payment_mode_display(),
                p.amount,
                p.reference or "",
                p.utr_number or "",
                p.bank_account.account_number_masked if p.bank_account else "",
                p.status,
            ])

    return response


@login_required
def cheque_clearing_desk(request: HttpRequest) -> HttpResponse:
    """
    Cheque Clearing Management Desk.
    Provides clear visibility and control over outgoing supplier cheques:
    - Pending Cheques
    - Cleared Cheques
    - Bounced Cheques
    Supports filtering by status, supplier, search (cheque number, notes), and date range.
    """
    user = request.user
    status_filter = request.GET.get("status", "pending")  # pending, cleared, bounced, all
    q = (request.GET.get("q") or "").strip()
    supplier_id = request.GET.get("supplier")
    date_from = request.GET.get("date_from")
    date_to = request.GET.get("date_to")

    cheques_qs = (
        SupplierPayment.objects.filter(supplier__owner=user, payment_mode="cheque")
        .select_related("supplier", "order", "bank_account")
        .order_by("-payment_date", "-id")
    )

    # Compute high-level KPI cards before specific status filter
    pending_total = cheques_qs.filter(cheque_clearing_status="pending").aggregate(
        total=Sum("amount"), count=Count("id")
    )
    cleared_total = cheques_qs.filter(cheque_clearing_status="cleared").aggregate(
        total=Sum("amount"), count=Count("id")
    )
    bounced_total = cheques_qs.filter(cheque_clearing_status="bounced").aggregate(
        total=Sum("amount"), count=Count("id")
    )

    # Apply filters
    if status_filter and status_filter != "all":
        cheques_qs = cheques_qs.filter(cheque_clearing_status=status_filter)

    if supplier_id:
        cheques_qs = cheques_qs.filter(supplier_id=supplier_id)

    if q:
        cheques_qs = cheques_qs.filter(
            Q(reference__icontains=q)
            | Q(supplier__name__icontains=q)
            | Q(notes__icontains=q)
            | Q(utr_number__icontains=q)
        )

    if date_from:
        d_from = parse_date(date_from)
        if d_from:
            cheques_qs = cheques_qs.filter(payment_date__gte=d_from)

    if date_to:
        d_to = parse_date(date_to)
        if d_to:
            cheques_qs = cheques_qs.filter(payment_date__lte=d_to)

    suppliers = Party.objects.filter(owner=user, party_type="supplier").order_by("name")

    context = {
        "cheques": cheques_qs,
        "status_filter": status_filter,
        "q": q,
        "supplier_id": supplier_id,
        "date_from": date_from,
        "date_to": date_to,
        "suppliers": suppliers,
        "pending_count": pending_total["count"] or 0,
        "pending_amount": quantize_money(pending_total["total"]),
        "cleared_count": cleared_total["count"] or 0,
        "cleared_amount": quantize_money(cleared_total["total"]),
        "bounced_count": bounced_total["count"] or 0,
        "bounced_amount": quantize_money(bounced_total["total"]),
    }
    return render(request, "khataapp/payables/cheque_desk.html", context)


@login_required
@require_POST
def clear_cheque_action(request: HttpRequest, payment_id: int) -> HttpResponse:
    """Action endpoint to clear a pending cheque."""
    payment = get_object_or_404(
        SupplierPayment, id=payment_id, supplier__owner=request.user, payment_mode="cheque"
    )
    notes = request.POST.get("notes", "")
    try:
        AdvancedSupplierPaymentService.mark_cheque_cleared(payment, user=request.user, notes=notes)
        messages.success(
            request,
            f"Cheque #{payment.reference or payment.id} of ₹{payment.amount} for {payment.supplier.name} successfully marked as CLEARED. General Ledger updated.",
        )
    except Exception as exc:
        messages.error(request, f"Failed to clear cheque: {str(exc)}")

    return redirect(request.META.get("HTTP_REFERER") or "khataapp:cheque_clearing_desk")


# =========================================================================
# SUPPLIER ADVANCE MANAGEMENT (PHASE B1-C UI & OPERATIONAL WORKFLOWS)
# =========================================================================

def _resolve_tenant_owner(user):
    """Resolves the root tenant user for multi-user enterprise tenants."""
    return getattr(user, "parent", None) or user


def _user_can_advance_action(user, action: str, request: Optional[HttpRequest] = None) -> bool:
    """
    Granular permission verification for supplier advances:
    - Superusers, staff, and tenant root owners always have full access.
    - Sub-users / employees are verified via APGS / RBAC / ABAC permission nodes:
      e.g. 'supplier_advances.view', 'supplier_advances.create', 'supplier_advances.adjust',
           'supplier_advances.refund', 'supplier_advances.reverse'.
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff or getattr(user, "parent_id", None) is None:
        return True
    return bool(
        evaluate_page_access(user, f"supplier_advances.{action}", request=request)
        or evaluate_page_access(user, f"supplier_advances_{action}", request=request)
    )


@login_required
def supplier_advances_dashboard(request: HttpRequest) -> HttpResponse:
    """Supplier Advances Dashboard & Register."""
    user = request.user
    if not _user_can_advance_action(user, "view", request=request):
        raise PermissionDenied("You do not have permission to view supplier advances.")

    tenant_owner = _resolve_tenant_owner(user)
    advances_qs = (
        SupplierPayment.objects.filter(supplier__owner=tenant_owner, is_advance=True)
        .select_related("supplier", "bank_account")
        .prefetch_related("adjustments", "refunds")
        .order_by("-payment_date", "-id")
    )

    # 1. Summary Metrics across ALL tenant advances
    all_advances = SupplierPayment.objects.filter(supplier__owner=tenant_owner, is_advance=True)
    active_advances_qs = all_advances.exclude(status="cancelled")

    total_advances_agg = active_advances_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    total_available_agg = active_advances_qs.aggregate(total=Sum("advance_balance"))["total"] or Decimal("0.00")

    total_adjusted_agg = (
        SupplierAdvanceAdjustment.objects.filter(owner=tenant_owner, status="active")
        .aggregate(total=Sum("adjusted_amount"))["total"] or Decimal("0.00")
    )

    total_refunded_agg = (
        SupplierAdvanceRefund.objects.filter(owner=tenant_owner, status="completed")
        .aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    )

    active_advances_count = active_advances_qs.filter(advance_balance__gt=0).count()

    # 2. Filter parameters
    supplier_id = request.GET.get("supplier_id")
    mode_filter = request.GET.get("mode")
    status_filter = request.GET.get("status")
    balance_filter = request.GET.get("balance")
    q = request.GET.get("q", "").strip()
    date_from = request.GET.get("date_from")
    date_to = request.GET.get("date_to")

    if supplier_id:
        advances_qs = advances_qs.filter(supplier_id=supplier_id)
    if mode_filter:
        advances_qs = advances_qs.filter(payment_mode=mode_filter)
    if status_filter:
        advances_qs = advances_qs.filter(status=status_filter)
    if balance_filter == "has_balance":
        advances_qs = advances_qs.filter(advance_balance__gt=0)
    elif balance_filter == "exhausted":
        advances_qs = advances_qs.filter(advance_balance=0)

    if q:
        advances_qs = advances_qs.filter(
            Q(reference__icontains=q)
            | Q(utr_number__icontains=q)
            | Q(supplier__name__icontains=q)
            | Q(notes__icontains=q)
        )

    if date_from:
        d_from = parse_date(date_from)
        if d_from:
            advances_qs = advances_qs.filter(payment_date__gte=d_from)
    if date_to:
        d_to = parse_date(date_to)
        if d_to:
            advances_qs = advances_qs.filter(payment_date__lte=d_to)

    # Pagination
    paginator = Paginator(advances_qs, 20)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    suppliers = Party.objects.filter(owner=tenant_owner, party_type="supplier").order_by("name")

    context = {
        "page_obj": page_obj,
        "suppliers": suppliers,
        "supplier_id": supplier_id,
        "mode_filter": mode_filter,
        "status_filter": status_filter,
        "balance_filter": balance_filter,
        "q": q,
        "date_from": date_from,
        "date_to": date_to,
        "total_advances": quantize_money(total_advances_agg),
        "total_available": quantize_money(total_available_agg),
        "total_adjusted": quantize_money(total_adjusted_agg),
        "total_refunded": quantize_money(total_refunded_agg),
        "active_advances_count": active_advances_count,
        "can_create": _user_can_advance_action(user, "create", request=request),
        "can_adjust": _user_can_advance_action(user, "adjust", request=request),
        "page_title": "Supplier Advance Register & Dashboard",
    }
    return render(request, "khataapp/payables/advances_dashboard.html", context)


@login_required
def supplier_advance_create_view(request: HttpRequest) -> HttpResponse:
    """Create a new Supplier Advance Payment."""
    user = request.user
    if not _user_can_advance_action(user, "create", request=request):
        raise PermissionDenied("You do not have permission to create supplier advances.")

    tenant_owner = _resolve_tenant_owner(user)

    if request.method == "POST":
        supplier_id = request.POST.get("supplier_id")
        amount_str = request.POST.get("amount", "0")
        payment_mode = request.POST.get("payment_mode", "bank")
        bank_account_id = request.POST.get("bank_account")
        payment_date_str = request.POST.get("payment_date")
        cheque_date_str = request.POST.get("cheque_date")
        reference = request.POST.get("reference", "").strip()
        utr_number = request.POST.get("utr_number", "").strip()
        notes = request.POST.get("notes", "").strip()
        idempotency_key = request.POST.get("idempotency_key", "").strip()

        # Tenant verification on supplier
        supplier = get_object_or_404(Party, id=supplier_id, owner=tenant_owner, party_type="supplier")

        try:
            amount = quantize_money(amount_str)
            if amount <= Decimal("0.00"):
                raise ValueError("Advance amount must be greater than zero.")

            payment_date = parse_date(payment_date_str) if payment_date_str else timezone.now().date()
            cheque_date = parse_date(cheque_date_str) if cheque_date_str else None

            bank_account = None
            if bank_account_id:
                bank_account = BankAccount.objects.filter(id=bank_account_id, connection__owner=tenant_owner).first()

            advance = AdvancedSupplierPaymentService.create_supplier_advance(
                supplier=supplier,
                amount=amount,
                payment_mode=payment_mode,
                user=tenant_owner,
                reference=reference,
                utr_number=utr_number,
                bank_account=bank_account,
                payment_date=payment_date,
                notes=notes,
                cheque_date=cheque_date,
                idempotency_key=idempotency_key or None,
            )

            messages.success(
                request,
                f"Supplier Advance #{advance.id} of ₹{advance.amount:,.2f} recorded successfully for {supplier.name}."
            )
            return redirect("khataapp:supplier_advance_detail", advance_id=advance.id)

        except Exception as exc:
            messages.error(request, f"Failed to record advance: {str(exc)}")

    suppliers = Party.objects.filter(owner=tenant_owner, party_type="supplier").order_by("name")
    bank_accounts = BankAccount.objects.filter(connection__owner=tenant_owner).select_related("connection__bank")

    context = {
        "suppliers": suppliers,
        "bank_accounts": bank_accounts,
        "selected_supplier_id": request.GET.get("supplier_id"),
        "page_title": "Issue Supplier Advance Payment",
    }
    return render(request, "khataapp/payables/advance_create.html", context)


@login_required
def supplier_advance_detail_view(request: HttpRequest, advance_id: int) -> HttpResponse:
    """Detailed view of a single Supplier Advance with Adjustments, Refunds, and Audit history."""
    user = request.user
    if not _user_can_advance_action(user, "view", request=request):
        raise PermissionDenied("You do not have permission to view supplier advance details.")

    tenant_owner = _resolve_tenant_owner(user)
    advance = get_object_or_404(
        SupplierPayment.objects.select_related("supplier", "bank_account", "approved_by"),
        id=advance_id,
        supplier__owner=tenant_owner,
        is_advance=True,
    )

    # Reconciled calculations
    stored_bal, calculated_bal, is_reconciled = AdvancedSupplierPaymentService.recalculate_advance_balance(advance)

    adjustments = advance.adjustments.select_related("order", "reversed_by").order_by("-adjusted_date", "-id")
    refunds = advance.refunds.select_related("bank_account", "gl_voucher").order_by("-refund_date", "-id")

    # Unpaid purchase orders for adjustment dropdown/modal
    unpaid_orders = Order.objects.filter(
        owner=tenant_owner,
        party=advance.supplier,
        order_type="PURCHASE",
        due_amount__gt=0,
    ).order_by("-created_at", "-id")

    bank_accounts = BankAccount.objects.filter(connection__owner=tenant_owner).select_related("connection__bank")

    # Total adjusted (active only)
    total_adjusted = adjustments.filter(status="active").aggregate(total=Sum("adjusted_amount"))["total"] or Decimal("0.00")
    total_refunded = refunds.filter(status="completed").aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    context = {
        "advance": advance,
        "stored_balance": stored_bal,
        "calculated_balance": calculated_bal,
        "is_reconciled": is_reconciled,
        "adjustments": adjustments,
        "refunds": refunds,
        "total_adjusted": quantize_money(total_adjusted),
        "total_refunded": quantize_money(total_refunded),
        "unpaid_orders": unpaid_orders,
        "bank_accounts": bank_accounts,
        "can_adjust": _user_can_advance_action(user, "adjust", request=request),
        "can_refund": _user_can_advance_action(user, "refund", request=request),
        "can_reverse": _user_can_advance_action(user, "reverse", request=request),
        "page_title": f"Supplier Advance #{advance.id} — {advance.supplier.name}",
    }
    return render(request, "khataapp/payables/advance_detail.html", context)


@login_required
@require_POST
def supplier_advance_adjust_view(request: HttpRequest, advance_id: int) -> HttpResponse:
    """Adjusts an advance against an eligible purchase bill."""
    user = request.user
    if not _user_can_advance_action(user, "adjust", request=request):
        raise PermissionDenied("You do not have permission to adjust supplier advances.")

    tenant_owner = _resolve_tenant_owner(user)
    advance = get_object_or_404(
        SupplierPayment.objects.select_related("supplier"),
        id=advance_id,
        supplier__owner=tenant_owner,
        is_advance=True,
    )

    order_id = request.POST.get("order_id")
    amount_str = request.POST.get("amount", "0")
    notes = request.POST.get("notes", "").strip()
    idempotency_key = request.POST.get("idempotency_key", "").strip()

    order = get_object_or_404(
        Order,
        id=order_id,
        owner=tenant_owner,
        order_type="PURCHASE",
    )

    try:
        amount = quantize_money(amount_str)
        adj = AdvancedSupplierPaymentService.adjust_supplier_advance(
            advance=advance,
            order=order,
            amount=amount,
            user=tenant_owner,
            notes=notes,
            idempotency_key=idempotency_key or None,
        )
        messages.success(
            request,
            f"Successfully adjusted ₹{adj.adjusted_amount:,.2f} of Advance #{advance.id} against Purchase Bill #{order.id}."
        )
    except Exception as exc:
        messages.error(request, f"Failed to adjust advance: {str(exc)}")

    return redirect("khataapp:supplier_advance_detail", advance_id=advance.id)


@login_required
@require_POST
def supplier_advance_refund_view(request: HttpRequest, advance_id: int) -> HttpResponse:
    """Records a refund from the available advance balance."""
    user = request.user
    if not _user_can_advance_action(user, "refund", request=request):
        raise PermissionDenied("You do not have permission to refund supplier advances.")

    tenant_owner = _resolve_tenant_owner(user)
    advance = get_object_or_404(
        SupplierPayment.objects.select_related("supplier"),
        id=advance_id,
        supplier__owner=tenant_owner,
        is_advance=True,
    )

    amount_str = request.POST.get("amount", "0")
    refund_mode = request.POST.get("refund_mode", "bank")
    bank_account_id = request.POST.get("bank_account")
    reference = request.POST.get("reference", "").strip()
    utr_number = request.POST.get("utr_number", "").strip()
    refund_date_str = request.POST.get("refund_date")
    notes = request.POST.get("notes", "").strip()
    idempotency_key = request.POST.get("idempotency_key", "").strip()

    try:
        amount = quantize_money(amount_str)
        refund_date = parse_date(refund_date_str) if refund_date_str else timezone.now().date()
        bank_account = None
        if bank_account_id:
            bank_account = BankAccount.objects.filter(id=bank_account_id, connection__owner=tenant_owner).first()

        refund_record = AdvancedSupplierPaymentService.record_advance_refund(
            advance=advance,
            amount=amount,
            refund_mode=refund_mode,
            user=tenant_owner,
            reference=reference,
            utr_number=utr_number,
            bank_account=bank_account,
            refund_date=refund_date,
            notes=notes,
            idempotency_key=idempotency_key or None,
        )
        messages.success(
            request,
            f"Successfully recorded refund #{refund_record.id} of ₹{refund_record.amount:,.2f} returned from {advance.supplier.name}."
        )
    except Exception as exc:
        messages.error(request, f"Failed to record refund: {str(exc)}")

    return redirect("khataapp:supplier_advance_detail", advance_id=advance.id)


@login_required
@require_POST
def supplier_advance_adjustment_reverse_view(request: HttpRequest, adjustment_id: int) -> HttpResponse:
    """Reverses an active advance knock-off / adjustment."""
    user = request.user
    if not _user_can_advance_action(user, "reverse", request=request):
        raise PermissionDenied("You do not have permission to reverse advance adjustments.")

    tenant_owner = _resolve_tenant_owner(user)
    adjustment = get_object_or_404(
        SupplierAdvanceAdjustment.objects.select_related("advance_payment__supplier", "order"),
        id=adjustment_id,
        owner=tenant_owner,
    )
    advance_id = adjustment.advance_payment_id

    reason = request.POST.get("reason", "").strip()
    if not reason:
        messages.error(request, "A reason is mandatory to reverse an advance adjustment.")
        return redirect("khataapp:supplier_advance_detail", advance_id=advance_id)


@login_required
@require_POST
def approve_payment_view(request, payment_id):
    """Maker-checker approval endpoint for pending_approval supplier payments."""
    tenant_owner = _resolve_tenant_owner(request.user)
    payment = get_object_or_404(SupplierPayment, id=payment_id, supplier__owner=tenant_owner)

    if payment.status == "completed":
        messages.info(
            request,
            f"Payment #{payment.id} pehle se approved aur completed hai (duplicate post prevented).",
        )
        return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")

    try:
        approved = AdvancedSupplierPaymentService.approve_supplier_payment(payment, request.user)
        messages.success(
            request,
            f"Payment #{approved.id} (₹{approved.amount:,.2f}) approved successfully. Bill due aur GL Voucher update ho gaya hai.",
        )
    except ValueError as exc:
        if "already" in str(exc).lower() or "completed" in str(exc).lower():
            messages.info(request, f"Payment #{payment.id} pehle hi process ho chuka hai: {exc}")
        else:
            messages.error(request, f"Payment #{payment.id} approve nahi ho paya (safe to retry): {exc}")
    except Exception as exc:
        messages.error(request, f"Payment #{payment.id} approve karne mein error aaya (safe to retry): {exc}")

    return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")


@login_required
@require_POST
def reject_payment_view(request, payment_id):
    """Maker-checker rejection endpoint for pending_approval supplier payments."""
    tenant_owner = _resolve_tenant_owner(request.user)
    payment = get_object_or_404(SupplierPayment, id=payment_id, supplier__owner=tenant_owner)
    reason = request.POST.get("reason", "").strip() or "Rejected via Payables desk"

    if payment.status == "rejected":
        messages.info(request, f"Payment #{payment.id} pehle se rejected hai.")
        return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")

    try:
        rejected = AdvancedSupplierPaymentService.reject_supplier_payment(payment, request.user, reason=reason)
        messages.warning(request, f"Payment #{rejected.id} rejected successfully.")
    except Exception as exc:
        messages.error(request, f"Payment #{payment.id} reject nahi ho paya (safe to retry): {exc}")

    return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")

    try:
        rev_adj = AdvancedSupplierPaymentService.reverse_advance_adjustment(
            adjustment=adjustment,
            user=tenant_owner,
            reason=reason,
        )
        messages.warning(
            request,
            f"Advance adjustment #{rev_adj.id} of ₹{rev_adj.adjusted_amount:,.2f} reversed successfully. Bill due and advance balance restored."
        )
    except Exception as exc:
        messages.error(request, f"Failed to reverse adjustment: {str(exc)}")

    return redirect("khataapp:supplier_advance_detail", advance_id=advance_id)


@login_required
@require_POST
def approve_payment_view(request, payment_id):
    """Maker-checker approval endpoint for pending_approval supplier payments."""
    tenant_owner = _resolve_tenant_owner(request.user)
    payment = get_object_or_404(SupplierPayment, id=payment_id, supplier__owner=tenant_owner)

    if payment.status == "completed":
        messages.info(
            request,
            f"Payment #{payment.id} pehle se approved aur completed hai (duplicate post prevented).",
        )
        return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")

    try:
        approved = AdvancedSupplierPaymentService.approve_supplier_payment(payment, request.user)
        messages.success(
            request,
            f"Payment #{approved.id} (₹{approved.amount:,.2f}) approved successfully. Bill due aur GL Voucher update ho gaya hai.",
        )
    except ValueError as exc:
        if "already" in str(exc).lower() or "completed" in str(exc).lower():
            messages.info(request, f"Payment #{payment.id} pehle hi process ho chuka hai: {exc}")
        else:
            messages.error(request, f"Payment #{payment.id} approve nahi ho paya (safe to retry): {exc}")
    except Exception as exc:
        messages.error(request, f"Payment #{payment.id} approve karne mein error aaya (safe to retry): {exc}")

    return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")


@login_required
@require_POST
def reject_payment_view(request, payment_id):
    """Maker-checker rejection endpoint for pending_approval supplier payments."""
    tenant_owner = _resolve_tenant_owner(request.user)
    payment = get_object_or_404(SupplierPayment, id=payment_id, supplier__owner=tenant_owner)
    reason = request.POST.get("reason", "").strip() or "Rejected via Payables desk"

    if payment.status == "rejected":
        messages.info(request, f"Payment #{payment.id} pehle se rejected hai.")
        return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")

    try:
        rejected = AdvancedSupplierPaymentService.reject_supplier_payment(payment, request.user, reason=reason)
        messages.warning(request, f"Payment #{rejected.id} rejected successfully.")
    except Exception as exc:
        messages.error(request, f"Payment #{payment.id} reject nahi ho paya (safe to retry): {exc}")

    return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")




@login_required
@require_POST
def bounce_cheque_action(request: HttpRequest, payment_id: int) -> HttpResponse:
    """Action endpoint to bounce an outgoing cheque."""
    payment = get_object_or_404(
        SupplierPayment, id=payment_id, supplier__owner=request.user, payment_mode="cheque"
    )
    reason = request.POST.get("reason", "Cheque dishonoured / bounced by bank")
    try:
        AdvancedSupplierPaymentService.mark_cheque_bounced(payment, user=request.user, reason=reason)
        messages.warning(
            request,
            f"Cheque #{payment.reference or payment.id} of ₹{payment.amount} for {payment.supplier.name} marked as BOUNCED. Purchase Bill #{payment.order_id} due balance has been restored.",
        )
    except Exception as exc:
        messages.error(request, f"Failed to record bounce: {str(exc)}")

    return redirect(request.META.get("HTTP_REFERER") or "khataapp:cheque_clearing_desk")


# =========================================================================
# SUPPLIER ADVANCE MANAGEMENT (PHASE B1-C UI & OPERATIONAL WORKFLOWS)
# =========================================================================

def _resolve_tenant_owner(user):
    """Resolves the root tenant user for multi-user enterprise tenants."""
    return getattr(user, "parent", None) or user


def _user_can_advance_action(user, action: str, request: Optional[HttpRequest] = None) -> bool:
    """
    Granular permission verification for supplier advances:
    - Superusers, staff, and tenant root owners always have full access.
    - Sub-users / employees are verified via APGS / RBAC / ABAC permission nodes:
      e.g. 'supplier_advances.view', 'supplier_advances.create', 'supplier_advances.adjust',
           'supplier_advances.refund', 'supplier_advances.reverse'.
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff or getattr(user, "parent_id", None) is None:
        return True
    return bool(
        evaluate_page_access(user, f"supplier_advances.{action}", request=request)
        or evaluate_page_access(user, f"supplier_advances_{action}", request=request)
    )


@login_required
def supplier_advances_dashboard(request: HttpRequest) -> HttpResponse:
    """Supplier Advances Dashboard & Register."""
    user = request.user
    if not _user_can_advance_action(user, "view", request=request):
        raise PermissionDenied("You do not have permission to view supplier advances.")

    tenant_owner = _resolve_tenant_owner(user)
    advances_qs = (
        SupplierPayment.objects.filter(supplier__owner=tenant_owner, is_advance=True)
        .select_related("supplier", "bank_account")
        .prefetch_related("adjustments", "refunds")
        .order_by("-payment_date", "-id")
    )

    # 1. Summary Metrics across ALL tenant advances
    all_advances = SupplierPayment.objects.filter(supplier__owner=tenant_owner, is_advance=True)
    active_advances_qs = all_advances.exclude(status="cancelled")

    total_advances_agg = active_advances_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    total_available_agg = active_advances_qs.aggregate(total=Sum("advance_balance"))["total"] or Decimal("0.00")

    total_adjusted_agg = (
        SupplierAdvanceAdjustment.objects.filter(owner=tenant_owner, status="active")
        .aggregate(total=Sum("adjusted_amount"))["total"] or Decimal("0.00")
    )

    total_refunded_agg = (
        SupplierAdvanceRefund.objects.filter(owner=tenant_owner, status="completed")
        .aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    )

    active_advances_count = active_advances_qs.filter(advance_balance__gt=0).count()

    # 2. Filter parameters
    supplier_id = request.GET.get("supplier_id")
    mode_filter = request.GET.get("mode")
    status_filter = request.GET.get("status")
    balance_filter = request.GET.get("balance")
    q = request.GET.get("q", "").strip()
    date_from = request.GET.get("date_from")
    date_to = request.GET.get("date_to")

    if supplier_id:
        advances_qs = advances_qs.filter(supplier_id=supplier_id)
    if mode_filter:
        advances_qs = advances_qs.filter(payment_mode=mode_filter)
    if status_filter:
        advances_qs = advances_qs.filter(status=status_filter)
    if balance_filter == "has_balance":
        advances_qs = advances_qs.filter(advance_balance__gt=0)
    elif balance_filter == "exhausted":
        advances_qs = advances_qs.filter(advance_balance=0)

    if q:
        advances_qs = advances_qs.filter(
            Q(reference__icontains=q)
            | Q(utr_number__icontains=q)
            | Q(supplier__name__icontains=q)
            | Q(notes__icontains=q)
        )

    if date_from:
        d_from = parse_date(date_from)
        if d_from:
            advances_qs = advances_qs.filter(payment_date__gte=d_from)
    if date_to:
        d_to = parse_date(date_to)
        if d_to:
            advances_qs = advances_qs.filter(payment_date__lte=d_to)

    # Pagination
    paginator = Paginator(advances_qs, 20)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    suppliers = Party.objects.filter(owner=tenant_owner, party_type="supplier").order_by("name")

    context = {
        "page_obj": page_obj,
        "suppliers": suppliers,
        "supplier_id": supplier_id,
        "mode_filter": mode_filter,
        "status_filter": status_filter,
        "balance_filter": balance_filter,
        "q": q,
        "date_from": date_from,
        "date_to": date_to,
        "total_advances": quantize_money(total_advances_agg),
        "total_available": quantize_money(total_available_agg),
        "total_adjusted": quantize_money(total_adjusted_agg),
        "total_refunded": quantize_money(total_refunded_agg),
        "active_advances_count": active_advances_count,
        "can_create": _user_can_advance_action(user, "create", request=request),
        "can_adjust": _user_can_advance_action(user, "adjust", request=request),
        "page_title": "Supplier Advance Register & Dashboard",
    }
    return render(request, "khataapp/payables/advances_dashboard.html", context)


@login_required
def supplier_advance_create_view(request: HttpRequest) -> HttpResponse:
    """Create a new Supplier Advance Payment."""
    user = request.user
    if not _user_can_advance_action(user, "create", request=request):
        raise PermissionDenied("You do not have permission to create supplier advances.")

    tenant_owner = _resolve_tenant_owner(user)

    if request.method == "POST":
        supplier_id = request.POST.get("supplier_id")
        amount_str = request.POST.get("amount", "0")
        payment_mode = request.POST.get("payment_mode", "bank")
        bank_account_id = request.POST.get("bank_account")
        payment_date_str = request.POST.get("payment_date")
        cheque_date_str = request.POST.get("cheque_date")
        reference = request.POST.get("reference", "").strip()
        utr_number = request.POST.get("utr_number", "").strip()
        notes = request.POST.get("notes", "").strip()
        idempotency_key = request.POST.get("idempotency_key", "").strip()

        # Tenant verification on supplier
        supplier = get_object_or_404(Party, id=supplier_id, owner=tenant_owner, party_type="supplier")

        try:
            amount = quantize_money(amount_str)
            if amount <= Decimal("0.00"):
                raise ValueError("Advance amount must be greater than zero.")

            payment_date = parse_date(payment_date_str) if payment_date_str else timezone.now().date()
            cheque_date = parse_date(cheque_date_str) if cheque_date_str else None

            bank_account = None
            if bank_account_id:
                bank_account = BankAccount.objects.filter(id=bank_account_id, connection__owner=tenant_owner).first()

            advance = AdvancedSupplierPaymentService.create_supplier_advance(
                supplier=supplier,
                amount=amount,
                payment_mode=payment_mode,
                user=tenant_owner,
                reference=reference,
                utr_number=utr_number,
                bank_account=bank_account,
                payment_date=payment_date,
                notes=notes,
                cheque_date=cheque_date,
                idempotency_key=idempotency_key or None,
            )

            messages.success(
                request,
                f"Supplier Advance #{advance.id} of ₹{advance.amount:,.2f} recorded successfully for {supplier.name}."
            )
            return redirect("khataapp:supplier_advance_detail", advance_id=advance.id)

        except Exception as exc:
            messages.error(request, f"Failed to record advance: {str(exc)}")

    suppliers = Party.objects.filter(owner=tenant_owner, party_type="supplier").order_by("name")
    bank_accounts = BankAccount.objects.filter(connection__owner=tenant_owner).select_related("connection__bank")

    context = {
        "suppliers": suppliers,
        "bank_accounts": bank_accounts,
        "selected_supplier_id": request.GET.get("supplier_id"),
        "page_title": "Issue Supplier Advance Payment",
    }
    return render(request, "khataapp/payables/advance_create.html", context)


@login_required
def supplier_advance_detail_view(request: HttpRequest, advance_id: int) -> HttpResponse:
    """Detailed view of a single Supplier Advance with Adjustments, Refunds, and Audit history."""
    user = request.user
    if not _user_can_advance_action(user, "view", request=request):
        raise PermissionDenied("You do not have permission to view supplier advance details.")

    tenant_owner = _resolve_tenant_owner(user)
    advance = get_object_or_404(
        SupplierPayment.objects.select_related("supplier", "bank_account", "approved_by"),
        id=advance_id,
        supplier__owner=tenant_owner,
        is_advance=True,
    )

    # Reconciled calculations
    stored_bal, calculated_bal, is_reconciled = AdvancedSupplierPaymentService.recalculate_advance_balance(advance)

    adjustments = advance.adjustments.select_related("order", "reversed_by").order_by("-adjusted_date", "-id")
    refunds = advance.refunds.select_related("bank_account", "gl_voucher").order_by("-refund_date", "-id")

    # Unpaid purchase orders for adjustment dropdown/modal
    unpaid_orders = Order.objects.filter(
        owner=tenant_owner,
        party=advance.supplier,
        order_type="PURCHASE",
        due_amount__gt=0,
    ).order_by("-created_at", "-id")

    bank_accounts = BankAccount.objects.filter(connection__owner=tenant_owner).select_related("connection__bank")

    # Total adjusted (active only)
    total_adjusted = adjustments.filter(status="active").aggregate(total=Sum("adjusted_amount"))["total"] or Decimal("0.00")
    total_refunded = refunds.filter(status="completed").aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    context = {
        "advance": advance,
        "stored_balance": stored_bal,
        "calculated_balance": calculated_bal,
        "is_reconciled": is_reconciled,
        "adjustments": adjustments,
        "refunds": refunds,
        "total_adjusted": quantize_money(total_adjusted),
        "total_refunded": quantize_money(total_refunded),
        "unpaid_orders": unpaid_orders,
        "bank_accounts": bank_accounts,
        "can_adjust": _user_can_advance_action(user, "adjust", request=request),
        "can_refund": _user_can_advance_action(user, "refund", request=request),
        "can_reverse": _user_can_advance_action(user, "reverse", request=request),
        "page_title": f"Supplier Advance #{advance.id} — {advance.supplier.name}",
    }
    return render(request, "khataapp/payables/advance_detail.html", context)


@login_required
@require_POST
def supplier_advance_adjust_view(request: HttpRequest, advance_id: int) -> HttpResponse:
    """Adjusts an advance against an eligible purchase bill."""
    user = request.user
    if not _user_can_advance_action(user, "adjust", request=request):
        raise PermissionDenied("You do not have permission to adjust supplier advances.")

    tenant_owner = _resolve_tenant_owner(user)
    advance = get_object_or_404(
        SupplierPayment.objects.select_related("supplier"),
        id=advance_id,
        supplier__owner=tenant_owner,
        is_advance=True,
    )

    order_id = request.POST.get("order_id")
    amount_str = request.POST.get("amount", "0")
    notes = request.POST.get("notes", "").strip()
    idempotency_key = request.POST.get("idempotency_key", "").strip()

    order = get_object_or_404(
        Order,
        id=order_id,
        owner=tenant_owner,
        order_type="PURCHASE",
    )

    try:
        amount = quantize_money(amount_str)
        adj = AdvancedSupplierPaymentService.adjust_supplier_advance(
            advance=advance,
            order=order,
            amount=amount,
            user=tenant_owner,
            notes=notes,
            idempotency_key=idempotency_key or None,
        )
        messages.success(
            request,
            f"Successfully adjusted ₹{adj.adjusted_amount:,.2f} of Advance #{advance.id} against Purchase Bill #{order.id}."
        )
    except Exception as exc:
        messages.error(request, f"Failed to adjust advance: {str(exc)}")

    return redirect("khataapp:supplier_advance_detail", advance_id=advance.id)


@login_required
@require_POST
def supplier_advance_refund_view(request: HttpRequest, advance_id: int) -> HttpResponse:
    """Records a refund from the available advance balance."""
    user = request.user
    if not _user_can_advance_action(user, "refund", request=request):
        raise PermissionDenied("You do not have permission to refund supplier advances.")

    tenant_owner = _resolve_tenant_owner(user)
    advance = get_object_or_404(
        SupplierPayment.objects.select_related("supplier"),
        id=advance_id,
        supplier__owner=tenant_owner,
        is_advance=True,
    )

    amount_str = request.POST.get("amount", "0")
    refund_mode = request.POST.get("refund_mode", "bank")
    bank_account_id = request.POST.get("bank_account")
    reference = request.POST.get("reference", "").strip()
    utr_number = request.POST.get("utr_number", "").strip()
    refund_date_str = request.POST.get("refund_date")
    notes = request.POST.get("notes", "").strip()
    idempotency_key = request.POST.get("idempotency_key", "").strip()

    try:
        amount = quantize_money(amount_str)
        refund_date = parse_date(refund_date_str) if refund_date_str else timezone.now().date()
        bank_account = None
        if bank_account_id:
            bank_account = BankAccount.objects.filter(id=bank_account_id, connection__owner=tenant_owner).first()

        refund_record = AdvancedSupplierPaymentService.record_advance_refund(
            advance=advance,
            amount=amount,
            refund_mode=refund_mode,
            user=tenant_owner,
            reference=reference,
            utr_number=utr_number,
            bank_account=bank_account,
            refund_date=refund_date,
            notes=notes,
            idempotency_key=idempotency_key or None,
        )
        messages.success(
            request,
            f"Successfully recorded refund #{refund_record.id} of ₹{refund_record.amount:,.2f} returned from {advance.supplier.name}."
        )
    except Exception as exc:
        messages.error(request, f"Failed to record refund: {str(exc)}")

    return redirect("khataapp:supplier_advance_detail", advance_id=advance.id)


@login_required
@require_POST
def supplier_advance_adjustment_reverse_view(request: HttpRequest, adjustment_id: int) -> HttpResponse:
    """Reverses an active advance knock-off / adjustment."""
    user = request.user
    if not _user_can_advance_action(user, "reverse", request=request):
        raise PermissionDenied("You do not have permission to reverse advance adjustments.")

    tenant_owner = _resolve_tenant_owner(user)
    adjustment = get_object_or_404(
        SupplierAdvanceAdjustment.objects.select_related("advance_payment__supplier", "order"),
        id=adjustment_id,
        owner=tenant_owner,
    )
    advance_id = adjustment.advance_payment_id

    reason = request.POST.get("reason", "").strip()
    if not reason:
        messages.error(request, "A reason is mandatory to reverse an advance adjustment.")
        return redirect("khataapp:supplier_advance_detail", advance_id=advance_id)


@login_required
@require_POST
def approve_payment_view(request, payment_id):
    """Maker-checker approval endpoint for pending_approval supplier payments."""
    tenant_owner = _resolve_tenant_owner(request.user)
    payment = get_object_or_404(SupplierPayment, id=payment_id, supplier__owner=tenant_owner)

    if payment.status == "completed":
        messages.info(
            request,
            f"Payment #{payment.id} pehle se approved aur completed hai (duplicate post prevented).",
        )
        return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")

    try:
        approved = AdvancedSupplierPaymentService.approve_supplier_payment(payment, request.user)
        messages.success(
            request,
            f"Payment #{approved.id} (₹{approved.amount:,.2f}) approved successfully. Bill due aur GL Voucher update ho gaya hai.",
        )
    except ValueError as exc:
        if "already" in str(exc).lower() or "completed" in str(exc).lower():
            messages.info(request, f"Payment #{payment.id} pehle hi process ho chuka hai: {exc}")
        else:
            messages.error(request, f"Payment #{payment.id} approve nahi ho paya (safe to retry): {exc}")
    except Exception as exc:
        messages.error(request, f"Payment #{payment.id} approve karne mein error aaya (safe to retry): {exc}")

    return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")


@login_required
@require_POST
def reject_payment_view(request, payment_id):
    """Maker-checker rejection endpoint for pending_approval supplier payments."""
    tenant_owner = _resolve_tenant_owner(request.user)
    payment = get_object_or_404(SupplierPayment, id=payment_id, supplier__owner=tenant_owner)
    reason = request.POST.get("reason", "").strip() or "Rejected via Payables desk"

    if payment.status == "rejected":
        messages.info(request, f"Payment #{payment.id} pehle se rejected hai.")
        return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")

    try:
        rejected = AdvancedSupplierPaymentService.reject_supplier_payment(payment, request.user, reason=reason)
        messages.warning(request, f"Payment #{rejected.id} rejected successfully.")
    except Exception as exc:
        messages.error(request, f"Payment #{payment.id} reject nahi ho paya (safe to retry): {exc}")

    return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")

    try:
        rev_adj = AdvancedSupplierPaymentService.reverse_advance_adjustment(
            adjustment=adjustment,
            user=tenant_owner,
            reason=reason,
        )
        messages.warning(
            request,
            f"Advance adjustment #{rev_adj.id} of ₹{rev_adj.adjusted_amount:,.2f} reversed successfully. Bill due and advance balance restored."
        )
    except Exception as exc:
        messages.error(request, f"Failed to reverse adjustment: {str(exc)}")

    return redirect("khataapp:supplier_advance_detail", advance_id=advance_id)


@login_required
@require_POST
def approve_payment_view(request, payment_id):
    """Maker-checker approval endpoint for pending_approval supplier payments."""
    tenant_owner = _resolve_tenant_owner(request.user)
    payment = get_object_or_404(SupplierPayment, id=payment_id, supplier__owner=tenant_owner)

    if payment.status == "completed":
        messages.info(
            request,
            f"Payment #{payment.id} pehle se approved aur completed hai (duplicate post prevented).",
        )
        return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")

    try:
        approved = AdvancedSupplierPaymentService.approve_supplier_payment(payment, request.user)
        messages.success(
            request,
            f"Payment #{approved.id} (₹{approved.amount:,.2f}) approved successfully. Bill due aur GL Voucher update ho gaya hai.",
        )
    except ValueError as exc:
        if "already" in str(exc).lower() or "completed" in str(exc).lower():
            messages.info(request, f"Payment #{payment.id} pehle hi process ho chuka hai: {exc}")
        else:
            messages.error(request, f"Payment #{payment.id} approve nahi ho paya (safe to retry): {exc}")
    except Exception as exc:
        messages.error(request, f"Payment #{payment.id} approve karne mein error aaya (safe to retry): {exc}")

    return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")


@login_required
@require_POST
def reject_payment_view(request, payment_id):
    """Maker-checker rejection endpoint for pending_approval supplier payments."""
    tenant_owner = _resolve_tenant_owner(request.user)
    payment = get_object_or_404(SupplierPayment, id=payment_id, supplier__owner=tenant_owner)
    reason = request.POST.get("reason", "").strip() or "Rejected via Payables desk"

    if payment.status == "rejected":
        messages.info(request, f"Payment #{payment.id} pehle se rejected hai.")
        return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")

    try:
        rejected = AdvancedSupplierPaymentService.reject_supplier_payment(payment, request.user, reason=reason)
        messages.warning(request, f"Payment #{rejected.id} rejected successfully.")
    except Exception as exc:
        messages.error(request, f"Payment #{payment.id} reject nahi ho paya (safe to retry): {exc}")

    return redirect(request.POST.get("next") or "khataapp:supplier_payment_history")



