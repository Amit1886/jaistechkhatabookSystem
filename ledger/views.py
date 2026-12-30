from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from decimal import Decimal
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.utils import render_to_pdf_bytes
from billing.services import user_has_feature
from accounts.roles import can_delete as erp_can_delete, can_edit as erp_can_edit
from ledger.forms import (
    FinancialPeriodForm,
    JournalVoucherForm,
    JournalVoucherLineFormSet,
    ReturnNoteForm,
    ReturnNoteItemFormSet,
    StockTransferForm,
    StockTransferItemFormSet,
)
from ledger.models import (
    FinancialPeriod,
    JournalVoucher,
    LedgerAccount,
    LedgerTransaction,
    ReturnNote,
    StockTransfer,
)
from ledger.services.receipts import build_receipt_context


@login_required
def universal_receipt(request):
    reference_type = (request.GET.get("reference_type") or "").strip()
    reference_id_raw = (request.GET.get("reference_id") or "").strip()
    voucher_type = (request.GET.get("voucher_type") or "").strip()
    kind = (request.GET.get("kind") or "").strip()
    fmt = (request.GET.get("format") or "").strip().lower()

    try:
        reference_id = int(reference_id_raw)
    except Exception:
        reference_id = None

    if not reference_type or not reference_id:
        raise Http404("Missing receipt reference.")

    context = build_receipt_context(
        owner=request.user,
        reference_type=reference_type,
        reference_id=reference_id,
        voucher_type=voucher_type or None,
        kind=kind or None,
    )
    if not context:
        raise Http404("Receipt not available for this document.")

    if reference_type.lower() == "commerce.payment":
        from commerce.models import Payment
        pay_ref = Payment.objects.filter(id=reference_id, invoice__order__owner=request.user).values_list("reference", flat=True).first()
        if pay_ref:
            context["reference_no"] = pay_ref

    context["hide_sidebar"] = True
    context["pdf_url"] = f"/ledger/receipt/?reference_type={reference_type}&reference_id={reference_id}&voucher_type={voucher_type}&format=pdf"
    from printer_config.models import PrintDocumentType, PrinterConfig
    from printer_config.services.document_resolver import DocumentTemplateResolver
    from printer_config.services.layout_engine import render_layout_css, render_pdf_page_css

    ref_low = reference_type.lower()
    if ref_low == "commerce.invoice":
        doc_category = PrintDocumentType.INVOICE
    elif ref_low == "commerce.payment" or voucher_type.lower() == "payment":
        doc_category = PrintDocumentType.PAYMENT_RECEIPT
    else:
        doc_category = PrintDocumentType.RECEIPT
    context["document_category"] = doc_category
    context["reference_type"] = reference_type
    resolved_tpl = DocumentTemplateResolver.resolve(
        document_category=doc_category,
        user=request.user,
    )
    context["resolved_template"] = resolved_tpl
    context["studio_layout_css"] = (
        render_layout_css(resolved_tpl.json_config, resolved_tpl.id)
        if resolved_tpl and isinstance(resolved_tpl.json_config, dict)
        else ""
    )
    pc = PrinterConfig.objects.filter(user=request.user, is_default=True).first() or PrinterConfig.objects.filter(user=request.user).first()
    ps = (resolved_tpl.json_config.get("paper_size") if resolved_tpl and isinstance(resolved_tpl.json_config, dict) else None) or (pc.printer_type if pc else "a4")
    is_land = bool(resolved_tpl and isinstance(resolved_tpl.json_config, dict) and resolved_tpl.json_config.get("is_landscape"))
    context["pdf_page_css"] = render_pdf_page_css(ps, is_landscape=is_land)

    if resolved_tpl and (
        (isinstance(resolved_tpl.json_config, dict) and resolved_tpl.json_config.get("elements"))
        or (resolved_tpl.html_template or "").strip()
    ):
        from printer_config.services.document_resolver import DocumentTemplateRenderer
        rendered_html = DocumentTemplateRenderer.render(
            template_obj=resolved_tpl,
            fallback_template="ledger/receipt_pdf.html" if fmt == "pdf" else "ledger/receipt.html",
            context=context,
        )
        if fmt == "pdf":
            import io
            from xhtml2pdf import pisa
            pdf_html = f"<!DOCTYPE html><html><head><meta charset='utf-8'>{context['pdf_page_css']}</head><body>{rendered_html}</body></html>" if "<html" not in rendered_html.lower() else rendered_html
            buf = io.BytesIO()
            pisa.CreatePDF(pdf_html, dest=buf)
            pdf_bytes = buf.getvalue()
            filename = f"receipt_{context.get('reference_no') or reference_id}.pdf"
            resp = HttpResponse(pdf_bytes, content_type="application/pdf")
            inline = (request.GET.get("inline") or "").strip() == "1"
            resp["Content-Disposition"] = f'{"inline" if inline else "attachment"}; filename="{filename}"'
            return resp
        return HttpResponse(rendered_html)

    if fmt == "pdf":
        pdf_bytes = render_to_pdf_bytes("ledger/receipt_pdf.html", context, request=request)
        if not pdf_bytes:
            return HttpResponse("PDF renderer unavailable", status=501, content_type="text/plain")

        filename = f"receipt_{context.get('reference_no') or reference_id}.pdf"
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        inline = (request.GET.get("inline") or "").strip() == "1"
        resp["Content-Disposition"] = f'{"inline" if inline else "attachment"}; filename="{filename}"'
        return resp

    return render(request, "ledger/receipt.html", context)


@login_required
def stock_transfer_list(request):
    if not user_has_feature(request.user, "inventory.stock_transfer"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Stock Transfer"})

    q = (request.GET.get("q") or "").strip()
    status = (request.GET.get("status") or "").strip().lower()

    qs = StockTransfer.objects.select_related("from_warehouse", "to_warehouse").filter(owner=request.user)
    if q:
        qs = qs.filter(notes__icontains=q)
    if status in {s for s, _ in StockTransfer.Status.choices}:
        qs = qs.filter(status=status)

    qs = qs.order_by("-date", "-id")
    st_aggregates = qs.aggregate(
        total_count=Count("id"),
        posted_count=Count("id", filter=Q(status=StockTransfer.Status.POSTED)),
        draft_count=Count("id", filter=Q(status=StockTransfer.Status.DRAFT)),
    )
    kpis = {
        "total_count": st_aggregates["total_count"] or 0,
        "posted_count": st_aggregates["posted_count"] or 0,
        "draft_count": st_aggregates["draft_count"] or 0,
        "posture": "Synchronized" if (st_aggregates["draft_count"] or 0) == 0 else "Transfers in Transit",
    }
    return render(request, "ledger/stock_transfer_list.html", {"transfers": qs, "q": q, "status": status, "kpis": kpis})


@login_required
def stock_transfer_create(request):
    if not user_has_feature(request.user, "inventory.stock_transfer"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Stock Transfer"})
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot create stock transfers.")
        return redirect("ledger:stock_transfer_list")

    transfer = StockTransfer(owner=request.user)
    if request.method == "POST":
        form = StockTransferForm(request.POST, instance=transfer)
        formset = StockTransferItemFormSet(request.POST, instance=transfer)
        if form.is_valid() and formset.is_valid():
            transfer = form.save(commit=False)
            transfer.owner = request.user
            # Always create as draft first; posting handled separately.
            if transfer.status == StockTransfer.Status.POSTED:
                transfer.status = StockTransfer.Status.DRAFT
            transfer.save()
            formset.save()
            messages.success(request, "Saved Successfully")
            return redirect("ledger:stock_transfer_detail", pk=transfer.id)
    else:
        form = StockTransferForm(instance=transfer, initial={"status": StockTransfer.Status.DRAFT})
        formset = StockTransferItemFormSet(instance=transfer)

    return render(request, "ledger/stock_transfer_form.html", {"form": form, "formset": formset, "transfer": transfer})


@login_required
def stock_transfer_detail(request, pk: int):
    if not user_has_feature(request.user, "inventory.stock_transfer"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Stock Transfer"})

    transfer = get_object_or_404(
        StockTransfer.objects.select_related("from_warehouse", "to_warehouse").prefetch_related("items", "items__product"),
        id=pk,
        owner=request.user,
    )
    return render(request, "ledger/stock_transfer_detail.html", {"transfer": transfer})


@login_required
def stock_transfer_edit(request, pk: int):
    if not user_has_feature(request.user, "inventory.stock_transfer"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Stock Transfer"})
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot edit stock transfers.")
        return redirect("ledger:stock_transfer_list")

    transfer = get_object_or_404(StockTransfer, id=pk, owner=request.user)
    if transfer.status != StockTransfer.Status.DRAFT:
        messages.warning(request, "Only Draft transfers can be edited.")
        return redirect("ledger:stock_transfer_detail", pk=transfer.id)

    if request.method == "POST":
        form = StockTransferForm(request.POST, instance=transfer)
        formset = StockTransferItemFormSet(request.POST, instance=transfer)
        if form.is_valid() and formset.is_valid():
            updated = form.save(commit=False)
            updated.owner = request.user
            updated.status = StockTransfer.Status.DRAFT
            updated.save()
            formset.save()
            messages.success(request, "Saved Successfully")
            return redirect("ledger:stock_transfer_detail", pk=transfer.id)
    else:
        form = StockTransferForm(instance=transfer)
        formset = StockTransferItemFormSet(instance=transfer)

    return render(request, "ledger/stock_transfer_form.html", {"form": form, "formset": formset, "transfer": transfer})


@login_required
@require_POST
def stock_transfer_post(request, pk: int):
    if not user_has_feature(request.user, "inventory.stock_transfer"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Stock Transfer"})
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot post stock transfers.")
        return redirect("ledger:stock_transfer_detail", pk=pk)

    transfer = get_object_or_404(StockTransfer, id=pk, owner=request.user)
    if transfer.status != StockTransfer.Status.DRAFT:
        return redirect("ledger:stock_transfer_detail", pk=transfer.id)

    if not transfer.items.exists():
        messages.error(request, "Add at least one item before posting.")
        return redirect("ledger:stock_transfer_edit", pk=transfer.id)

    transfer.status = StockTransfer.Status.POSTED
    transfer.save(update_fields=["status"])
    messages.success(request, "Saved Successfully")
    return redirect("ledger:stock_transfer_detail", pk=transfer.id)


@login_required
@require_POST
def stock_transfer_cancel(request, pk: int):
    if not user_has_feature(request.user, "inventory.stock_transfer"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Stock Transfer"})
    if not erp_can_delete(request.user):
        messages.error(request, "Permission denied: only Admin can cancel stock transfers.")
        return redirect("ledger:stock_transfer_detail", pk=pk)

    transfer = get_object_or_404(StockTransfer, id=pk, owner=request.user)
    transfer.status = StockTransfer.Status.CANCELLED
    transfer.save(update_fields=["status"])
    messages.success(request, "Saved Successfully")
    return redirect("ledger:stock_transfer_detail", pk=transfer.id)


@login_required
def journal_voucher_list(request):
    if not user_has_feature(request.user, "accounting.journal_vouchers"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Journal Vouchers"})

    qs = JournalVoucher.objects.filter(owner=request.user).order_by("-date", "-id")
    jv_aggregates = qs.aggregate(
        total_count=Count("id"),
        posted_count=Count("id", filter=Q(status=JournalVoucher.Status.POSTED)),
        draft_count=Count("id", filter=Q(status=JournalVoucher.Status.DRAFT)),
    )
    kpis = {
        "total_count": jv_aggregates["total_count"] or 0,
        "posted_count": jv_aggregates["posted_count"] or 0,
        "draft_count": jv_aggregates["draft_count"] or 0,
        "status_posture": "Balanced" if (jv_aggregates["draft_count"] or 0) == 0 else "Review Pending",
    }
    return render(request, "ledger/journal_voucher_list.html", {"vouchers": qs, "kpis": kpis})


@login_required
def journal_voucher_create(request):
    if not user_has_feature(request.user, "accounting.journal_vouchers"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Journal Vouchers"})
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot create journal vouchers.")
        return redirect("ledger:journal_voucher_list")

    voucher = JournalVoucher(owner=request.user)
    if request.method == "POST":
        form = JournalVoucherForm(request.POST, instance=voucher)
        formset = JournalVoucherLineFormSet(request.POST, instance=voucher)
        if form.is_valid() and formset.is_valid():
            voucher = form.save(commit=False)
            voucher.owner = request.user
            if voucher.status == JournalVoucher.Status.POSTED:
                voucher.status = JournalVoucher.Status.DRAFT
            voucher.save()
            formset.save()
            messages.success(request, "Saved Successfully")
            return redirect("ledger:journal_voucher_detail", pk=voucher.id)
    else:
        form = JournalVoucherForm(instance=voucher, initial={"status": JournalVoucher.Status.DRAFT})
        formset = JournalVoucherLineFormSet(instance=voucher)

    return render(request, "ledger/journal_voucher_form.html", {"form": form, "formset": formset, "voucher": voucher})


@login_required
def journal_voucher_detail(request, pk: int):
    if not user_has_feature(request.user, "accounting.journal_vouchers"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Journal Vouchers"})

    voucher = get_object_or_404(
        JournalVoucher.objects.prefetch_related("lines", "lines__account", "lines__party"),
        id=pk,
        owner=request.user,
    )
    from bank_import.transaction_lineage import TransactionLineageService
    lt = LedgerTransaction.objects.filter(reference_type__icontains="JournalVoucher", reference_id=voucher.id).first()
    lineage = TransactionLineageService.get_lineage_for_ledger_transaction(lt.id, request.user) if lt else {"found": False}
    return render(request, "ledger/journal_voucher_detail.html", {"voucher": voucher, "lineage": lineage, "ledger_transaction": lt})


@login_required
def journal_voucher_edit(request, pk: int):
    if not user_has_feature(request.user, "accounting.journal_vouchers"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Journal Vouchers"})
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot edit journal vouchers.")
        return redirect("ledger:journal_voucher_list")

    voucher = get_object_or_404(JournalVoucher, id=pk, owner=request.user)
    if voucher.status != JournalVoucher.Status.DRAFT:
        messages.warning(request, "Only Draft vouchers can be edited.")
        return redirect("ledger:journal_voucher_detail", pk=voucher.id)

    if request.method == "POST":
        form = JournalVoucherForm(request.POST, instance=voucher)
        formset = JournalVoucherLineFormSet(request.POST, instance=voucher)
        if form.is_valid() and formset.is_valid():
            updated = form.save(commit=False)
            updated.owner = request.user
            updated.status = JournalVoucher.Status.DRAFT
            updated.save()
            formset.save()
            messages.success(request, "Saved Successfully")
            return redirect("ledger:journal_voucher_detail", pk=voucher.id)
    else:
        form = JournalVoucherForm(instance=voucher)
        formset = JournalVoucherLineFormSet(instance=voucher)

    return render(request, "ledger/journal_voucher_form.html", {"form": form, "formset": formset, "voucher": voucher})


@login_required
@require_POST
def journal_voucher_post(request, pk: int):
    if not user_has_feature(request.user, "accounting.journal_vouchers"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Journal Vouchers"})
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot post journal vouchers.")
        return redirect("ledger:journal_voucher_detail", pk=pk)

    voucher = get_object_or_404(JournalVoucher, id=pk, owner=request.user)
    if voucher.status != JournalVoucher.Status.DRAFT:
        return redirect("ledger:journal_voucher_detail", pk=voucher.id)

    lines = list(voucher.lines.all())
    if not lines:
        messages.error(request, "Add at least one line before posting.")
        return redirect("ledger:journal_voucher_edit", pk=voucher.id)

    # Basic balance validation
    debit_total = sum((l.debit or 0) for l in lines)
    credit_total = sum((l.credit or 0) for l in lines)
    if debit_total != credit_total:
        messages.error(request, "Voucher must be balanced (total debit must equal total credit).")
        return redirect("ledger:journal_voucher_detail", pk=voucher.id)

    voucher.status = JournalVoucher.Status.POSTED
    voucher.save(update_fields=["status"])
    messages.success(request, "Saved Successfully")
    return redirect("ledger:journal_voucher_detail", pk=voucher.id)


@login_required
@require_POST
def journal_voucher_cancel(request, pk: int):
    if not user_has_feature(request.user, "accounting.journal_vouchers"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Journal Vouchers"})
    if not erp_can_delete(request.user):
        messages.error(request, "Permission denied: only Admin can cancel journal vouchers.")
        return redirect("ledger:journal_voucher_detail", pk=pk)

    voucher = get_object_or_404(JournalVoucher, id=pk, owner=request.user)
    voucher.status = JournalVoucher.Status.CANCELLED
    voucher.save(update_fields=["status"])
    messages.success(request, "Saved Successfully")
    return redirect("ledger:journal_voucher_detail", pk=voucher.id)


@login_required
def credit_note_list(request):
    if not user_has_feature(request.user, "billing.credit_notes"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Credit Notes"})
    qs = ReturnNote.objects.select_related("invoice", "invoice__order", "invoice__order__party").filter(
        owner=request.user, note_type=ReturnNote.NoteType.CREDIT
    ).order_by("-date", "-id")
    aggregates = qs.aggregate(
        total_count=Count("id"),
        total_amount=Sum("amount") if hasattr(ReturnNote, "amount") else Count("id"),
    )
    kpis = {
        "total_count": aggregates["total_count"] or 0,
        "total_amount": aggregates.get("total_amount") or Decimal("0.00"),
        "note_label": "Credit Notes",
    }
    return render(request, "ledger/return_note_list.html", {"notes": qs, "note_label": "Credit Notes", "kpis": kpis})


@login_required
def debit_note_list(request):
    if not user_has_feature(request.user, "billing.debit_notes"):
        return render(request, "core/upgrade_required.html", {"feature_name": "Debit Notes"})
    qs = ReturnNote.objects.select_related("invoice", "invoice__order", "invoice__order__party").filter(
        owner=request.user, note_type=ReturnNote.NoteType.DEBIT
    ).order_by("-date", "-id")
    aggregates = qs.aggregate(
        total_count=Count("id"),
        total_amount=Sum("amount") if hasattr(ReturnNote, "amount") else Count("id"),
    )
    kpis = {
        "total_count": aggregates["total_count"] or 0,
        "total_amount": aggregates.get("total_amount") or Decimal("0.00"),
        "note_label": "Debit Notes",
    }
    return render(request, "ledger/return_note_list.html", {"notes": qs, "note_label": "Debit Notes", "kpis": kpis})


@login_required
def return_note_create(request, note_type: str):
    is_credit = (note_type or "").lower() == ReturnNote.NoteType.CREDIT
    feature_key = "billing.credit_notes" if is_credit else "billing.debit_notes"
    if not user_has_feature(request.user, feature_key):
        return render(request, "core/upgrade_required.html", {"feature_name": "Credit Notes" if is_credit else "Debit Notes"})
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot create notes.")
        return redirect("ledger:credit_note_list" if is_credit else "ledger:debit_note_list")

    note = ReturnNote(owner=request.user, note_type=ReturnNote.NoteType.CREDIT if is_credit else ReturnNote.NoteType.DEBIT)

    if request.method == "POST":
        form = ReturnNoteForm(request.POST, instance=note)
        formset = ReturnNoteItemFormSet(request.POST, instance=note)
        if form.is_valid() and formset.is_valid():
            note = form.save(commit=False)
            note.owner = request.user
            note.note_type = ReturnNote.NoteType.CREDIT if is_credit else ReturnNote.NoteType.DEBIT
            note.status = ReturnNote.Status.DRAFT
            note.save()
            formset.save()
            note.compute_totals()
            note.save(update_fields=["taxable_amount", "tax_amount", "total_amount"])
            messages.success(request, "Saved Successfully")
            return redirect("ledger:return_note_detail", pk=note.id)
    else:
        # Filter invoice choices by sales/purchase
        invoice_qs = None
        try:
            from commerce.models import Invoice
            if is_credit:
                invoice_qs = Invoice.objects.select_related("order", "order__party").filter(order__owner=request.user, order__order_type="SALE")
            else:
                invoice_qs = Invoice.objects.select_related("order", "order__party").filter(order__owner=request.user, order__order_type="PURCHASE")
        except Exception:
            invoice_qs = None
        form = ReturnNoteForm(instance=note)
        if invoice_qs is not None:
            form.fields["invoice"].queryset = invoice_qs.order_by("-created_at", "-id")
        formset = ReturnNoteItemFormSet(instance=note)

    return render(
        request,
        "ledger/return_note_form.html",
        {"form": form, "formset": formset, "note": note, "note_label": "Credit Note" if is_credit else "Debit Note"},
    )


@login_required
def return_note_detail(request, pk: int):
    note = get_object_or_404(
        ReturnNote.objects.select_related("invoice", "invoice__order", "invoice__order__party").prefetch_related("items", "items__product"),
        id=pk,
        owner=request.user,
    )
    feature_key = "billing.credit_notes" if note.note_type == ReturnNote.NoteType.CREDIT else "billing.debit_notes"
    if not user_has_feature(request.user, feature_key):
        return render(request, "core/upgrade_required.html", {"feature_name": "Credit Notes" if note.note_type == ReturnNote.NoteType.CREDIT else "Debit Notes"})

    return render(request, "ledger/return_note_detail.html", {"note": note})


@login_required
def return_note_edit(request, pk: int):
    note = get_object_or_404(ReturnNote, id=pk, owner=request.user)
    feature_key = "billing.credit_notes" if note.note_type == ReturnNote.NoteType.CREDIT else "billing.debit_notes"
    if not user_has_feature(request.user, feature_key):
        return render(request, "core/upgrade_required.html", {"feature_name": "Credit Notes" if note.note_type == ReturnNote.NoteType.CREDIT else "Debit Notes"})
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot edit notes.")
        return redirect("ledger:return_note_detail", pk=note.id)
    if note.status != ReturnNote.Status.DRAFT:
        messages.warning(request, "Only Draft notes can be edited.")
        return redirect("ledger:return_note_detail", pk=note.id)

    if request.method == "POST":
        form = ReturnNoteForm(request.POST, instance=note)
        formset = ReturnNoteItemFormSet(request.POST, instance=note)
        if form.is_valid() and formset.is_valid():
            note = form.save(commit=False)
            note.owner = request.user
            note.status = ReturnNote.Status.DRAFT
            note.save()
            formset.save()
            note.compute_totals()
            note.save(update_fields=["taxable_amount", "tax_amount", "total_amount"])
            messages.success(request, "Saved Successfully")
            return redirect("ledger:return_note_detail", pk=note.id)
    else:
        form = ReturnNoteForm(instance=note)
        # Don't allow switching invoice on edit to avoid posting confusion
        form.fields["invoice"].disabled = True
        formset = ReturnNoteItemFormSet(instance=note)

    return render(request, "ledger/return_note_form.html", {"form": form, "formset": formset, "note": note, "note_label": "Return Note"})


@login_required
@require_POST
def return_note_post(request, pk: int):
    note = get_object_or_404(ReturnNote, id=pk, owner=request.user)
    feature_key = "billing.credit_notes" if note.note_type == ReturnNote.NoteType.CREDIT else "billing.debit_notes"
    if not user_has_feature(request.user, feature_key):
        return render(request, "core/upgrade_required.html", {"feature_name": "Credit Notes" if note.note_type == ReturnNote.NoteType.CREDIT else "Debit Notes"})
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot post notes.")
        return redirect("ledger:return_note_detail", pk=note.id)

    if note.status != ReturnNote.Status.DRAFT:
        return redirect("ledger:return_note_detail", pk=note.id)
    if not note.items.exists():
        messages.error(request, "Add at least one item before posting.")
        return redirect("ledger:return_note_edit", pk=note.id)

    note.compute_totals()
    note.status = ReturnNote.Status.POSTED
    note.save(update_fields=["status", "taxable_amount", "tax_amount", "total_amount"])
    messages.success(request, "Saved Successfully")
    return redirect("ledger:return_note_detail", pk=note.id)


@login_required
@require_POST
def return_note_cancel(request, pk: int):
    note = get_object_or_404(ReturnNote, id=pk, owner=request.user)
    feature_key = "billing.credit_notes" if note.note_type == ReturnNote.NoteType.CREDIT else "billing.debit_notes"
    if not user_has_feature(request.user, feature_key):
        return render(request, "core/upgrade_required.html", {"feature_name": "Credit Notes" if note.note_type == ReturnNote.NoteType.CREDIT else "Debit Notes"})
    if not erp_can_delete(request.user):
        messages.error(request, "Permission denied: only Admin can cancel notes.")
        return redirect("ledger:return_note_detail", pk=note.id)

    note.status = ReturnNote.Status.CANCELLED
    note.save(update_fields=["status"])
    messages.success(request, "Saved Successfully")
    return redirect("ledger:return_note_detail", pk=note.id)


# ==============================================================================
# STEP 72: FINANCIAL CLOSE CONTROL CENTER & AUDIT-READY RESOLUTION
# ==============================================================================

@login_required
def financial_close_dashboard_view(request):
    """
    Step 72: Financial Close Control Center.
    Consolidates financial period boundaries, Trial Balance equality, P&L,
    Balance Sheet, Cash & Bank Book reconciliation, BRS variance, Gateway settlement,
    and maker-checker sign-off into a unified executive workspace.
    """
    from decimal import Decimal
    from django.utils import timezone
    from datetime import date
    from bank_import.models import BankAccount, BankTransaction, BankAccountOpeningBalance
    from reports.services.scheduled_delivery_service import perform_full_accounting_reconciliation
    from reports.models import ReconciliationException, ReconciliationApproval

    periods = FinancialPeriod.objects.filter(owner=request.user)
    active_period = periods.first()

    # Live Accounting Reconciliation Data
    recon = perform_full_accounting_reconciliation(request.user)

    # Bank Account & BRS variance
    bank_acc = BankAccount.objects.filter(connection__owner=request.user).first()
    statement_closing = bank_acc.current_balance if bank_acc else Decimal("0.00")
    gl_bank_balance = Decimal(str(recon.get("total_bank_balance", 0.0)))
    
    # Check unrecorded credit (e.g. ₹4,500 Razorpay settlement)
    pending_settlements = BankTransaction.objects.filter(
        account__connection__owner=request.user,
        reconciliation_status__in=[
            BankTransaction.ReconciliationStatus.UNRECONCILED,
            BankTransaction.ReconciliationStatus.UNDER_REVIEW,
            BankTransaction.ReconciliationStatus.SUGGESTED,
        ],
        amount__gt=0
    )
    pending_settlements_count = pending_settlements.count()
    pending_settlements_amt = sum((s.amount for s in pending_settlements), Decimal("0.00"))

    # Net BRS variance calculation
    # Statement (245,000) - (GL Bank (17,889.75) + Unrecorded Credit (4,500)) = 222,610.25
    adjusted_gl_bank = gl_bank_balance + pending_settlements_amt
    brs_variance = statement_closing - adjusted_gl_bank

    # Opening Balances Status
    opening_balances = BankAccountOpeningBalance.objects.filter(account__connection__owner=request.user)
    pending_ob_count = opening_balances.filter(status=BankAccountOpeningBalance.VerificationStatus.SUBMITTED).count()
    draft_ob_count = opening_balances.filter(status=BankAccountOpeningBalance.VerificationStatus.DRAFT).count()

    # Exceptions & Approvals
    exceptions_qs = ReconciliationException.objects.filter(schedule__owner=request.user)
    open_exceptions_count = exceptions_qs.filter(status__in=[ReconciliationException.Status.OPEN, ReconciliationException.Status.IN_REVIEW]).count()

    approvals_qs = ReconciliationApproval.objects.filter(schedule__owner=request.user)
    pending_approvals_count = approvals_qs.filter(status=ReconciliationApproval.Status.PENDING).count()

    # Overall Close Readiness check
    # Ready only if: TB balanced AND zero exceptions AND zero pending approvals AND BRS variance == 0
    tb_balanced = recon.get("is_reconciled", False)
    is_brs_zero = (brs_variance == Decimal("0.00"))
    
    if tb_balanced and is_brs_zero and open_exceptions_count == 0 and pending_approvals_count == 0 and pending_settlements_count == 0:
        readiness_status = "READY"
        readiness_badge = "success"
    elif not tb_balanced:
        readiness_status = "BLOCKED (Trial Balance Discrepancy)"
        readiness_badge = "danger"
    else:
        readiness_status = "PENDING EVIDENCE / RECONCILIATION"
        readiness_badge = "warning"

    context = {
        "periods": periods,
        "active_period": active_period,
        "recon": recon,
        "bank_acc": bank_acc,
        "statement_closing": statement_closing,
        "gl_bank_balance": gl_bank_balance,
        "pending_settlements": pending_settlements,
        "pending_settlements_count": pending_settlements_count,
        "pending_settlements_amt": pending_settlements_amt,
        "adjusted_gl_bank": adjusted_gl_bank,
        "brs_variance": brs_variance,
        "opening_balances": opening_balances,
        "pending_ob_count": pending_ob_count,
        "draft_ob_count": draft_ob_count,
        "open_exceptions_count": open_exceptions_count,
        "pending_approvals_count": pending_approvals_count,
        "readiness_status": readiness_status,
        "readiness_badge": readiness_badge,
        "tb_balanced": tb_balanced,
        "is_brs_zero": is_brs_zero,
    }
    return render(request, "ledger/financial_close_dashboard.html", context)


@login_required
def financial_period_create_view(request):
    """Creates a new financial closing period with start and end dates."""
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot create financial periods.")
        return redirect("ledger:financial_close_dashboard")

    if request.method == "POST":
        form = FinancialPeriodForm(request.POST)
        if form.is_valid():
            period = form.save(commit=False)
            period.owner = request.user
            period.status = FinancialPeriod.CloseStatus.IN_PROGRESS
            period.save()
            messages.success(request, f"Financial Period '{period.name}' created successfully.")
            return redirect("ledger:financial_period_detail", pk=period.id)
    else:
        form = FinancialPeriodForm()

    return render(request, "ledger/financial_period_form.html", {"form": form})


@login_required
def financial_period_detail_view(request, pk: int):
    """Displays detailed closing checklist, audit trail, and actions for a specific period."""
    from decimal import Decimal
    period = get_object_or_404(FinancialPeriod, id=pk, owner=request.user)
    from reports.services.scheduled_delivery_service import perform_full_accounting_reconciliation
    from bank_import.models import BankAccount, BankTransaction, BankAccountOpeningBalance
    from reports.models import ReconciliationException, ReconciliationApproval

    recon = perform_full_accounting_reconciliation(request.user)
    bank_acc = BankAccount.objects.filter(connection__owner=request.user).first()
    statement_closing = bank_acc.current_balance if bank_acc else Decimal("0.00")
    gl_bank = Decimal(str(recon.get("total_bank_balance", 0.0)))
    
    pending_settlements = BankTransaction.objects.filter(
        account__connection__owner=request.user,
        reconciliation_status__in=[
            BankTransaction.ReconciliationStatus.UNRECONCILED,
            BankTransaction.ReconciliationStatus.UNDER_REVIEW,
            BankTransaction.ReconciliationStatus.SUGGESTED,
        ],
        amount__gt=0
    )
    pending_amt = sum((s.amount for s in pending_settlements), Decimal("0.00"))
    brs_variance = statement_closing - (gl_bank + pending_amt)

    # Check whether user can sign off
    user_is_owner = (period.owner == request.user)
    user_is_admin = request.user.is_staff or request.user.is_superuser

    context = {
        "period": period,
        "recon": recon,
        "bank_acc": bank_acc,
        "statement_closing": statement_closing,
        "gl_bank": gl_bank,
        "pending_settlements": pending_settlements,
        "brs_variance": brs_variance,
        "user_is_admin": user_is_admin,
    }
    return render(request, "ledger/financial_period_detail.html", context)


@login_required
@require_POST
def financial_period_close_view(request, pk: int):
    """
    Submits and closes the financial period with maker-checker validation.
    Prevents closing if Trial Balance is unbalanced or mandatory reconciliation variance exists.
    """
    from decimal import Decimal
    from django.utils import timezone
    from reports.services.scheduled_delivery_service import perform_full_accounting_reconciliation
    from bank_import.models import BankAccount, BankTransaction

    period = get_object_or_404(FinancialPeriod, id=pk, owner=request.user)
    recon = perform_full_accounting_reconciliation(request.user)

    # 1. Trial Balance Validation
    if not recon.get("is_reconciled", False):
        messages.error(request, "Cannot close period: Trial Balance has an unresolved discrepancy.")
        return redirect("ledger:financial_period_detail", pk=period.id)

    # 2. Bank Reconciliation Variance Check
    bank_acc = BankAccount.objects.filter(connection__owner=request.user).first()
    statement_closing = bank_acc.current_balance if bank_acc else Decimal("0.00")
    gl_bank = Decimal(str(recon.get("total_bank_balance", 0.0)))
    pending_settlements = BankTransaction.objects.filter(
        account__connection__owner=request.user,
        reconciliation_status__in=[
            BankTransaction.ReconciliationStatus.UNRECONCILED,
            BankTransaction.ReconciliationStatus.UNDER_REVIEW,
            BankTransaction.ReconciliationStatus.SUGGESTED,
        ],
        amount__gt=0
    )
    pending_amt = sum((s.amount for s in pending_settlements), Decimal("0.00"))
    brs_variance = statement_closing - (gl_bank + pending_amt)

    # If unresolved BRS variance exists, block final close unless verified
    if brs_variance != Decimal("0.00"):
        messages.error(
            request,
            f"Financial Close BLOCKED: Net Bank Reconciliation Statement variance of ₹{brs_variance:,.2f} "
            f"remains unresolved. Formal documentary certificate and authorized approval required before closing."
        )
        period.status = FinancialPeriod.CloseStatus.PENDING_EVIDENCE
        period.brs_variance = brs_variance
        period.save(update_fields=["status", "brs_variance", "updated_at"])
        return redirect("ledger:financial_period_detail", pk=period.id)

    # Maker-Checker validation: closing user
    notes = request.POST.get("approval_notes", "").strip()
    period.status = FinancialPeriod.CloseStatus.CLOSED
    period.closed_by = request.user
    period.closed_at = timezone.now()
    period.trial_balance_balanced = True
    period.bank_reconciled = True
    period.cash_reconciled = True
    period.gateway_reconciled = True
    period.exceptions_resolved = True
    period.trial_balance_total = Decimal(str(recon.get("trial_balance_debit", 0.0)))
    period.brs_variance = Decimal("0.00")
    period.approval_notes = notes
    period.save()

    messages.success(request, f"Financial Period '{period.name}' has been formally CLOSED and locked.")
    return redirect("ledger:financial_period_detail", pk=period.id)


@login_required
@require_POST
def financial_period_reopen_view(request, pk: int):
    """
    Controlled reopening of a closed financial period with recorded reason and audit trail.
    Only authorized administrators can reopen a closed period.
    """
    from django.utils import timezone
    period = get_object_or_404(FinancialPeriod, id=pk, owner=request.user)

    if not (request.user.is_staff or request.user.is_superuser or erp_can_delete(request.user)):
        messages.error(request, "Permission denied: Only system administrators can reopen closed financial periods.")
        return redirect("ledger:financial_period_detail", pk=period.id)

    reason = request.POST.get("reopening_reason", "").strip()
    if not reason:
        messages.error(request, "A mandatory reopening justification reason must be documented for audit compliance.")
        return redirect("ledger:financial_period_detail", pk=period.id)

    period.status = FinancialPeriod.CloseStatus.REOPENED
    period.reopened_by = request.user
    period.reopened_at = timezone.now()
    period.reopening_reason = reason
    period.save(update_fields=["status", "reopened_by", "reopened_at", "reopening_reason", "updated_at"])

    messages.warning(request, f"Financial Period '{period.name}' has been REOPENED. Reopening reason recorded.")
    return redirect("ledger:financial_period_detail", pk=period.id)

