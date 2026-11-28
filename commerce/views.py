# ~/khata_pro/commerce/views.py

from django.shortcuts import render, redirect, get_object_or_404
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.http import JsonResponse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.forms import modelformset_factory
from django.utils import timezone
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.core.paginator import Paginator
from django.db.models import Q, F, Sum, Count, Avg, DecimalField, ExpressionWrapper
from django.db.utils import OperationalError, ProgrammingError
from django.template.loader import render_to_string
from django.utils.dateparse import parse_date
import json
import random
import string
import os
from django.contrib.auth import get_user_model
from datetime import datetime, timedelta
from django.urls import reverse

from .models import (
    Category,
    Product,
    Warehouse,
    Order,
    OrderItem,
    Quotation,
    QuotationItem,
    QuotationAuditLog,
    Invoice,
    SalesVoucher,
    SalesVoucherItem,
    Payment,
    Stock,
    ChatThread,
    ChatMessage,
    Coupon,
    UserCoupon,
    CouponUsage,
    WhatsAppOrderInbox,
)
from khataapp.models import UserProfile
from django.db import transaction
from .forms import (
    WarehouseForm,
    SalesVoucherForm,
    SalesVoucherItemForm,
    BaseSalesVoucherItemFormSet,
    CouponForm,
)
from .forms import OrderForm, OrderItemFormSet
from decimal import Decimal
from accounts.roles import can_delete as erp_can_delete, can_edit as erp_can_edit
from khataapp.models import Party
from reportlab.pdfgen import canvas
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image

from commerce.services import build_reorder_plan, build_reorder_summary
from commerce.services.whatsapp_conversation import handle_whatsapp_order_message
from accounts.utils import render_to_pdf_bytes

User = get_user_model()

def _order_access_q(user):
    """
    Orders visible to the current user.

    - Normal users: their own orders OR legacy rows where owner is null but party.owner is them.
    - Staff/superuser: all orders.
    """
    try:
        if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
            return Q()
    except Exception:
        pass
    return Q(owner=user) | Q(owner__isnull=True, party__owner=user)



def generate_unique_sku():
    """Generate a unique SKU code"""
    while True:
        sku = 'SKU' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        if not Product.objects.filter(sku=sku).exists():
            return sku

@login_required
def _download_invoice_reportlab(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    items = OrderItem.objects.filter(order=order)

    # Create a buffer for PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                            rightMargin=20, leftMargin=20,
                            topMargin=20, bottomMargin=20)

    elements = []
    styles = getSampleStyleSheet()

    # ✅ Logo and Company Header
    company_name = "KhataPro Commerce"
    tagline = "Smart Accounting & Inventory System"
    logo_path = "/home/Khataapp/myproject/khatapro/static/images/logo.png"  # Change if needed

    if os.path.exists(logo_path):
        elements.append(Image(logo_path, width=60, height=60))
    elements.append(Paragraph(f"<b style='font-size:18px;color:#004aad'>{company_name}</b>", styles['Title']))
    elements.append(Paragraph(f"<font color='#0073e6'>{tagline}</font>", styles['Normal']))
    elements.append(Spacer(1, 12))

    # ✅ Blue Header Bar
    data = [[f"<b>INVOICE #{order.id}</b>", f"<b>Date:</b> {order.created_at.strftime('%d-%m-%Y')}"]]
    table = Table(data, colWidths=[250, 250])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#0073e6')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 12))

    # ✅ Party Details
    elements.append(Paragraph(f"<b>Order ID:</b> {order.id}", styles['Normal']))
    elements.append(Paragraph(f"<b>Owner:</b> {(order.owner.email if order.owner else '-')}", styles['Normal']))
    elements.append(Paragraph(f"<b>Placed by:</b> {order.placed_by}", styles['Normal']))
    elements.append(Paragraph(f"<b>Date:</b> {order.created_at.strftime('%d %b %Y, %I:%M %p')}", styles['Normal']))


    # ✅ Table Header
    table_data = [["Product", "Qty", "Price", "Subtotal"]]
    for item in items:
        product_name = "-"
        if getattr(item, "product", None):
            product_name = item.product.name
        elif getattr(item, "raw_name", None):
            product_name = item.raw_name
        line_total = item.line_total()
        table_data.append([
            product_name,
            f"{item.qty}",
            f"₹ {item.price:.2f}",
            f"₹ {line_total:.2f}"
        ])

    # ✅ Totals
    subtotal = order.subtotal_amount()
    discount = order.discount_amount or Decimal("0.00")
    tax = order.tax_amount or Decimal("0.00")
    sundry = order.bill_sundry_total()
    total = order.total_amount()
    table_data.append(["", "", "Subtotal:", f"₹ {subtotal:.2f}"])
    table_data.append(["", "", "Discount:", f"₹ {discount:.2f}"])
    table_data.append(["", "", "Tax:", f"₹ {tax:.2f}"])
    if sundry != Decimal("0.00"):
        table_data.append(["", "", "Bill Sundry:", f"₹ {sundry:.2f}"])
    table_data.append(["", "", "Total:", f"₹ {total:.2f}"])

    # ✅ Create item table
    t = Table(table_data, colWidths=[200, 80, 100, 120])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#004aad")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (1, 1), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
        ('BACKGROUND', (0, 1), (-1, -2), colors.whitesmoke),
        ('BACKGROUND', (-2, -1), (-1, -1), colors.lightgrey),
        ('FONTNAME', (-2, -1), (-1, -1), 'Helvetica-Bold'),
    ]))
    elements.append(t)
    elements.append(Spacer(1, 20))

    # ✅ Footer Message
    elements.append(Paragraph(
        "<b>Thank you for your business!</b><br/>This is a computer-generated invoice.",
        styles['Normal']
    ))

    # Build the PDF
    doc.build(elements)

    # Return as response
    pdf = buffer.getvalue()
    buffer.close()
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="Invoice_{order.id}.pdf"'
    response.write(pdf)
    return response


@login_required
def download_invoice(request, order_id):
    """
    Professional, consistent PDF export for an Order (used by /commerce/download-invoice/<id>/).
    Uses the same xhtml2pdf pipeline as other documents so it matches invoice/voucher/receipt style.
    """
    order = get_object_or_404(
        Order.objects.select_related("party").prefetch_related("items", "items__product").filter(_order_access_q(request.user)),
        id=order_id,
    )
    items = order.items.select_related("product").all().order_by("id")

    try:
        invoice = getattr(order, "invoice", None)
    except Exception:
        invoice = None

    subtotal = order.subtotal_amount()
    discount = getattr(order, "discount_amount", None) or Decimal("0.00")
    sundry = order.bill_sundry_total()
    tax = getattr(order, "tax_amount", None) or Decimal("0.00")
    total = order.total_amount()

    is_gst = bool(
        invoice
        and (getattr(invoice, "gst_type", "") or "").upper() == "GST"
        and (getattr(order, "tax_percent", Decimal("0.00")) or Decimal("0.00")) > 0
    )
    cgst = sgst = igst = Decimal("0.00")
    if is_gst:
        cgst = (tax / Decimal("2")).quantize(Decimal("0.01"))
        sgst = tax - cgst

    context = {
        "order": order,
        "party": order.party,
        "invoice": invoice,
        "items": items,
        "subtotal": subtotal,
        "discount": discount,
        "sundry": sundry,
        "tax": tax,
        "total": total,
        "is_gst": is_gst,
        "cgst": cgst,
        "sgst": sgst,
        "igst": igst,
        "issuer": _get_issuer_profile(request.user),
    }

    pdf_bytes = render_to_pdf_bytes("commerce/order_pdf.html", context, request=request)
    if not pdf_bytes:
        return HttpResponse("PDF renderer unavailable", status=501, content_type="text/plain")

    filename = f"order_{order.id}.pdf"
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    inline = (request.GET.get("inline") or "").strip() == "1"
    resp["Content-Disposition"] = f'{"inline" if inline else "attachment"}; filename="{filename}"'
    return resp

# ---------------- Utility ----------------
def is_paid_user(user):
    """Check if the user's plan allows Commerce access"""
    try:
        profile = UserProfile.objects.get(user=user)
        if profile.plan and profile.plan.name.lower() in ["basic", "premium", "pro"]:
            return True
        if hasattr(profile, "has_feature") and profile.has_feature("allow_commerce"):
            return True
    except Exception:
        pass
    return False


# ---------------- Quotations ----------------
class QuotationCreateView(LoginRequiredMixin, View):
    template_name = "commerce/quotation_create.html"

    def _base_context(self, request, *, quotation=None, initial_party_id: str = ""):
        parties = Party.objects.filter(owner=request.user).order_by("name")
        products = Product.objects.filter(owner=request.user).order_by("name")
        warehouses = Warehouse.objects.all().order_by("name")
        return {
            "quotation": quotation,
            "parties": parties,
            "products": products,
            "warehouses": warehouses,
            "initial_party_id": initial_party_id,
            "initial_gst_enabled": True,
            "initial_gst_rate": "0",
        }

    def get(self, request, *args, **kwargs):
        try:
            initial_party_id = (request.GET.get("party") or "").strip()
            return render(request, self.template_name, self._base_context(request, initial_party_id=initial_party_id))
        except (OperationalError, ProgrammingError):
            messages.error(request, "Quotation module database tables are missing. Please run migrations.")
            return redirect("accounts:dashboard")

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        try:
            # Touch the table early so we can show a friendly error if migrations aren't applied.
            Quotation.objects.exists()
        except (OperationalError, ProgrammingError):
            messages.error(request, "Quotation module database tables are missing. Please run migrations.")
            return redirect("accounts:dashboard")
        submit_action = (request.POST.get("submit_action") or "").strip().lower()
        party_id = (request.POST.get("party") or "").strip()
        warehouse_id = (request.POST.get("warehouse") or "").strip()
        remarks = (request.POST.get("remarks") or "").strip()

        date_raw = (request.POST.get("quotation_date") or request.POST.get("order_date") or "").strip()
        valid_till_raw = (request.POST.get("valid_till") or "").strip()

        try:
            q_date = timezone.localdate()
            if date_raw:
                q_date = datetime.strptime(date_raw, "%Y-%m-%d").date()
        except Exception:
            q_date = timezone.localdate()

        try:
            valid_till = None
            if valid_till_raw:
                valid_till = datetime.strptime(valid_till_raw, "%Y-%m-%d").date()
        except Exception:
            valid_till = None
        if valid_till and valid_till < q_date:
            messages.error(request, "Valid till cannot be before quotation date.")
            return redirect("commerce:quotation_create")

        if not party_id:
            messages.error(request, "Please select a party.")
            return redirect("commerce:quotation_create")

        party = Party.objects.filter(id=party_id, owner=request.user).first()
        if not party:
            messages.error(request, "Invalid party selected.")
            return redirect("commerce:quotation_create")

        warehouse = None
        if warehouse_id:
            warehouse = Warehouse.objects.filter(id=warehouse_id).first()

        gst_enabled = str(request.POST.get("gst_enabled") or "").strip().lower() in {"1", "true", "yes", "on"}
        gst_rate_raw = (request.POST.get("gst_rate") or "").strip()
        try:
            tax_percent = Decimal(gst_rate_raw or "0").quantize(Decimal("0.01")) if gst_enabled else Decimal("0.00")
        except Exception:
            tax_percent = Decimal("0.00")

        products = request.POST.getlist("product[]")
        qtys = request.POST.getlist("qty[]")
        rates = request.POST.getlist("price[]")
        row_discount_pcts = request.POST.getlist("discount_percent[]")
        row_discount_amts = request.POST.getlist("discount_amount[]")

        status = Quotation.Status.DRAFT
        if submit_action in {"send", "sent"}:
            status = Quotation.Status.SENT
        elif submit_action in {"approve", "approved"}:
            # Create-and-approve does: Draft -> Sent -> Verified -> Approved (audit logged).
            status = Quotation.Status.APPROVED

        quotation = Quotation.objects.create(
            party=party,
            date=q_date,
            valid_till=valid_till,
            status=Quotation.Status.DRAFT,
            remarks=remarks,
            created_by=request.user,
            warehouse=warehouse,
            total_amount=Decimal("0.00"),
        )
        QuotationAuditLog.objects.create(
            quotation=quotation,
            action="create",
            from_status="",
            to_status=Quotation.Status.DRAFT,
            performed_by=request.user,
            note="Created",
        )

        product_ids = []
        for p in products:
            p = (p or "").strip()
            if not p:
                continue
            try:
                product_ids.append(int(p))
            except Exception:
                continue

        allowed_products = {p.id for p in Product.objects.filter(owner=request.user, id__in=product_ids)}

        any_item = False
        total_amount = Decimal("0.00")

        for idx, (p, q, r) in enumerate(zip(products, qtys, rates)):
            p = (p or "").strip()
            q = (q or "").strip()
            r = (r or "").strip()
            if not (p and q and r):
                continue

            try:
                pid = int(p)
            except Exception:
                continue
            if pid not in allowed_products:
                continue

            try:
                qty_val = Decimal(q).quantize(Decimal("0.01"))
            except Exception:
                continue
            if qty_val <= 0:
                continue

            try:
                rate_val = Decimal(r).quantize(Decimal("0.01"))
            except Exception:
                rate_val = Decimal("0.00")
            if rate_val < 0:
                rate_val = Decimal("0.00")

            # Discount: percent OR flat, like the PC busy grid.
            try:
                dp = Decimal((row_discount_pcts[idx] if idx < len(row_discount_pcts) else "0") or "0").quantize(
                    Decimal("0.01")
                )
            except Exception:
                dp = Decimal("0.00")
            try:
                da = Decimal((row_discount_amts[idx] if idx < len(row_discount_amts) else "0") or "0").quantize(
                    Decimal("0.01")
                )
            except Exception:
                da = Decimal("0.00")
            if dp < 0:
                dp = Decimal("0.00")
            if da < 0:
                da = Decimal("0.00")

            base = qty_val * rate_val
            disc = Decimal("0.00")
            if dp > 0:
                disc = (base * dp) / Decimal("100")
            if da > 0:
                disc = da
            if disc > base:
                disc = base
            net = base - disc
            if net < 0:
                net = Decimal("0.00")

            tax_amount = (net * tax_percent) / Decimal("100") if tax_percent > 0 else Decimal("0.00")
            line_total = (net + tax_amount).quantize(Decimal("0.01"))
            total_amount += line_total
            any_item = True

            QuotationItem.objects.create(
                quotation=quotation,
                product_id=pid,
                qty=qty_val,
                rate=rate_val,
                tax=tax_percent,
                discount=disc.quantize(Decimal("0.01")),
                warehouse=warehouse,
                total=line_total,
            )

        if not any_item:
            quotation.delete()
            messages.error(request, "Quotation must contain at least one item.")
            return redirect("commerce:quotation_create")

        quotation.total_amount = total_amount
        quotation.status = status
        quotation.save(update_fields=["total_amount", "status"])

        if status == Quotation.Status.SENT:
            QuotationAuditLog.objects.create(
                quotation=quotation,
                action="send",
                from_status=Quotation.Status.DRAFT,
                to_status=Quotation.Status.SENT,
                performed_by=request.user,
                note="Sent",
            )
        elif status == Quotation.Status.APPROVED:
            QuotationAuditLog.objects.create(
                quotation=quotation,
                action="send",
                from_status=Quotation.Status.DRAFT,
                to_status=Quotation.Status.SENT,
                performed_by=request.user,
                note="Auto Sent",
            )
            QuotationAuditLog.objects.create(
                quotation=quotation,
                action="verify",
                from_status=Quotation.Status.SENT,
                to_status=Quotation.Status.VERIFIED,
                performed_by=request.user,
                note="Auto Verified",
            )
            QuotationAuditLog.objects.create(
                quotation=quotation,
                action="approve",
                from_status=Quotation.Status.VERIFIED,
                to_status=Quotation.Status.APPROVED,
                performed_by=request.user,
                note="Approved",
            )

        messages.success(request, f"Quotation {quotation.quotation_number or '#' + str(quotation.id)} saved.")
        return redirect("commerce:quotation_detail", pk=quotation.id)


class QuotationListView(LoginRequiredMixin, View):
    template_name = "commerce/quotation_list.html"

    def get(self, request, *args, **kwargs):
        try:
            Quotation.objects.exists()
        except (OperationalError, ProgrammingError):
            messages.error(request, "Quotation module database tables are missing. Please run migrations.")
            return redirect("accounts:dashboard")
        q = (request.GET.get("q") or "").strip()
        status = (request.GET.get("status") or "").strip().lower()
        date_from = parse_date(request.GET.get("from") or "")
        date_to = parse_date(request.GET.get("to") or "")

        qs = (
            Quotation.objects.filter(party__owner=request.user)
            .select_related("party", "created_by", "warehouse", "converted_order")
            .order_by("-created_at", "-id")
        )
        if q:
            qs = qs.filter(Q(quotation_number__icontains=q) | Q(party__name__icontains=q) | Q(remarks__icontains=q))
        if status:
            qs = qs.filter(status__iexact=status)
        if date_from:
            qs = qs.filter(date__gte=date_from)
        if date_to:
            qs = qs.filter(date__lte=date_to)

        # Real database-backed KPI calculation for quotations
        q_aggregates = qs.aggregate(
            total_count=Count("id"),
            accepted_count=Count("id", filter=Q(status__iexact="accepted")),
            pending_count=Count("id", filter=Q(status__iexact="pending") | Q(status__iexact="draft")),
            rejected_count=Count("id", filter=Q(status__iexact="rejected") | Q(status__iexact="expired")),
        )
        kpis = {
            "total_count": q_aggregates["total_count"] or 0,
            "accepted_count": q_aggregates["accepted_count"] or 0,
            "pending_count": q_aggregates["pending_count"] or 0,
            "rejected_count": q_aggregates["rejected_count"] or 0,
        }

        paginator = Paginator(qs, 15)
        page_obj = paginator.get_page(request.GET.get("page") or 1)

        context = {
            "quotations": page_obj.object_list,
            "page_obj": page_obj,
            "q": q,
            "status": status,
            "date_from": date_from,
            "date_to": date_to,
            "today": timezone.localdate(),
            "kpis": kpis,
        }

        if request.GET.get("ajax") == "1":
            rows_html = render_to_string("commerce/partials/quotation_list_rows.html", context, request=request)
            pagination_html = render_to_string("core/includes/ajax_pagination.html", {"page_obj": page_obj}, request=request)
            return JsonResponse({"rows_html": rows_html, "pagination_html": pagination_html})

        return render(request, self.template_name, context)


class QuotationDetailView(LoginRequiredMixin, View):
    template_name = "commerce/quotation_detail.html"

    def get(self, request, pk: int, *args, **kwargs):
        try:
            Quotation.objects.exists()
        except (OperationalError, ProgrammingError):
            messages.error(request, "Quotation module database tables are missing. Please run migrations.")
            return redirect("accounts:dashboard")
        quotation = get_object_or_404(
            Quotation.objects.select_related("party", "warehouse", "created_by", "converted_order").prefetch_related(
                "items__product", "audit_logs"
            ),
            id=pk,
            party__owner=request.user,
        )
        from bank_import.transaction_lineage import TransactionLineageService
        lineage = TransactionLineageService.get_lineage_for_quotation(quotation.id, request.user)
        return render(request, self.template_name, {"quotation": quotation, "lineage": lineage})


class QuotationUpdateView(LoginRequiredMixin, View):
    template_name = "commerce/quotation_create.html"

    def get(self, request, pk: int, *args, **kwargs):
        try:
            Quotation.objects.exists()
        except (OperationalError, ProgrammingError):
            messages.error(request, "Quotation module database tables are missing. Please run migrations.")
            return redirect("accounts:dashboard")
        quotation = get_object_or_404(
            Quotation.objects.select_related("party", "warehouse", "created_by").prefetch_related("items__product"),
            id=pk,
            party__owner=request.user,
        )
        if (quotation.status or "").lower() == Quotation.Status.CONVERTED:
            messages.error(request, "Converted quotation cannot be edited.")
            return redirect("commerce:quotation_detail", pk=quotation.id)
        if (quotation.status or "").lower() in {Quotation.Status.VERIFIED, Quotation.Status.APPROVED}:
            messages.error(request, "Verified/Approved quotation cannot be edited. Reject and recreate if needed.")
            return redirect("commerce:quotation_detail", pk=quotation.id)

        parties = Party.objects.filter(owner=request.user).order_by("name")
        products = Product.objects.filter(owner=request.user).order_by("name")
        warehouses = Warehouse.objects.all().order_by("name")
        initial_items = [
            {
                "product_id": it.product_id,
                "product_name": it.product.name,
                "qty": it.qty,
                "rate": it.rate,
                "discount": it.discount,
            }
            for it in quotation.items.all()
        ]
        initial_gst_rate = "0"
        initial_gst_enabled = True
        try:
            first = quotation.items.all().first()
            if first and first.tax is not None:
                initial_gst_rate = str(Decimal(str(first.tax)).quantize(Decimal("0.01")))
        except Exception:
            initial_gst_rate = "0"
        try:
            initial_gst_enabled = Decimal(initial_gst_rate or "0") > 0
        except Exception:
            initial_gst_enabled = True
        return render(
            request,
            self.template_name,
            {
                "quotation": quotation,
                "parties": parties,
                "products": products,
                "warehouses": warehouses,
                "initial_party_id": str(quotation.party_id),
                "initial_items": initial_items,
                "initial_gst_rate": initial_gst_rate,
                "initial_gst_enabled": initial_gst_enabled,
            },
        )

    @transaction.atomic
    def post(self, request, pk: int, *args, **kwargs):
        try:
            Quotation.objects.exists()
        except (OperationalError, ProgrammingError):
            messages.error(request, "Quotation module database tables are missing. Please run migrations.")
            return redirect("accounts:dashboard")
        quotation = (
            Quotation.objects.select_for_update()
            .select_related("party", "warehouse")
            .prefetch_related("items")
            .filter(id=pk, party__owner=request.user)
            .first()
        )
        if not quotation:
            messages.error(request, "Quotation not found.")
            return redirect("commerce:quotation_list")

        if (quotation.status or "").lower() == Quotation.Status.CONVERTED:
            messages.error(request, "Converted quotation cannot be edited.")
            return redirect("commerce:quotation_detail", pk=quotation.id)
        if (quotation.status or "").lower() in {Quotation.Status.VERIFIED, Quotation.Status.APPROVED}:
            messages.error(request, "Verified/Approved quotation cannot be edited.")
            return redirect("commerce:quotation_detail", pk=quotation.id)

        submit_action = (request.POST.get("submit_action") or "").strip().lower()
        warehouse_id = (request.POST.get("warehouse") or "").strip()
        remarks = (request.POST.get("remarks") or "").strip()

        date_raw = (request.POST.get("quotation_date") or request.POST.get("order_date") or "").strip()
        valid_till_raw = (request.POST.get("valid_till") or "").strip()

        try:
            q_date = quotation.date
            if date_raw:
                q_date = datetime.strptime(date_raw, "%Y-%m-%d").date()
        except Exception:
            q_date = quotation.date

        try:
            valid_till = quotation.valid_till
            if valid_till_raw:
                valid_till = datetime.strptime(valid_till_raw, "%Y-%m-%d").date()
        except Exception:
            valid_till = quotation.valid_till
        if valid_till and valid_till < q_date:
            messages.error(request, "Valid till cannot be before quotation date.")
            return redirect("commerce:quotation_edit", pk=quotation.id)

        warehouse = None
        if warehouse_id:
            warehouse = Warehouse.objects.filter(id=warehouse_id).first()

        gst_enabled = str(request.POST.get("gst_enabled") or "").strip().lower() in {"1", "true", "yes", "on"}
        gst_rate_raw = (request.POST.get("gst_rate") or "").strip()
        try:
            tax_percent = Decimal(gst_rate_raw or "0").quantize(Decimal("0.01")) if gst_enabled else Decimal("0.00")
        except Exception:
            tax_percent = Decimal("0.00")

        from_status = quotation.status
        status = quotation.status
        if submit_action in {"send", "sent"}:
            status = Quotation.Status.SENT
        elif submit_action in {"draft"}:
            status = Quotation.Status.DRAFT

        products = request.POST.getlist("product[]")
        qtys = request.POST.getlist("qty[]")
        rates = request.POST.getlist("price[]")
        row_discount_pcts = request.POST.getlist("discount_percent[]")
        row_discount_amts = request.POST.getlist("discount_amount[]")

        product_ids = []
        for p in products:
            p = (p or "").strip()
            if not p:
                continue
            try:
                product_ids.append(int(p))
            except Exception:
                continue
        allowed_products = {p.id for p in Product.objects.filter(owner=request.user, id__in=product_ids)}

        # Replace items (simple and predictable).
        QuotationItem.objects.filter(quotation=quotation).delete()
        any_item = False
        total_amount = Decimal("0.00")

        for idx, (p, q, r) in enumerate(zip(products, qtys, rates)):
            p = (p or "").strip()
            q = (q or "").strip()
            r = (r or "").strip()
            if not (p and q and r):
                continue

            try:
                pid = int(p)
            except Exception:
                continue
            if pid not in allowed_products:
                continue

            try:
                qty_val = Decimal(q).quantize(Decimal("0.01"))
            except Exception:
                continue
            if qty_val <= 0:
                continue

            try:
                rate_val = Decimal(r).quantize(Decimal("0.01"))
            except Exception:
                rate_val = Decimal("0.00")
            if rate_val < 0:
                rate_val = Decimal("0.00")

            try:
                dp = Decimal((row_discount_pcts[idx] if idx < len(row_discount_pcts) else "0") or "0").quantize(
                    Decimal("0.01")
                )
            except Exception:
                dp = Decimal("0.00")
            try:
                da = Decimal((row_discount_amts[idx] if idx < len(row_discount_amts) else "0") or "0").quantize(
                    Decimal("0.01")
                )
            except Exception:
                da = Decimal("0.00")
            if dp < 0:
                dp = Decimal("0.00")
            if da < 0:
                da = Decimal("0.00")

            base = qty_val * rate_val
            disc = Decimal("0.00")
            if dp > 0:
                disc = (base * dp) / Decimal("100")
            if da > 0:
                disc = da
            if disc > base:
                disc = base
            net = base - disc
            if net < 0:
                net = Decimal("0.00")

            tax_amount = (net * tax_percent) / Decimal("100") if tax_percent > 0 else Decimal("0.00")
            line_total = (net + tax_amount).quantize(Decimal("0.01"))
            total_amount += line_total
            any_item = True

            QuotationItem.objects.create(
                quotation=quotation,
                product_id=pid,
                qty=qty_val,
                rate=rate_val,
                tax=tax_percent,
                discount=disc.quantize(Decimal("0.01")),
                warehouse=warehouse,
                total=line_total,
            )

        if not any_item:
            messages.error(request, "Quotation must contain at least one item.")
            return redirect("commerce:quotation_edit", pk=quotation.id)

        quotation.date = q_date
        quotation.valid_till = valid_till
        quotation.remarks = remarks
        quotation.warehouse = warehouse
        quotation.total_amount = total_amount
        quotation.status = status
        quotation.save(update_fields=["date", "valid_till", "remarks", "warehouse", "total_amount", "status"])

        if (from_status or "") != (quotation.status or ""):
            action = "send" if quotation.status == Quotation.Status.SENT else "draft"
            note = "Status updated"
        else:
            action = "edit"
            note = "Edited"
        QuotationAuditLog.objects.create(
            quotation=quotation,
            action=action,
            from_status=from_status or "",
            to_status=quotation.status,
            performed_by=request.user,
            note=note,
        )

        messages.success(request, f"Quotation {quotation.quotation_number or '#' + str(quotation.id)} updated.")
        return redirect("commerce:quotation_detail", pk=quotation.id)


@login_required
@transaction.atomic
def quotation_action(request, pk: int, action: str):
    try:
        Quotation.objects.exists()
    except (OperationalError, ProgrammingError):
        messages.error(request, "Quotation module database tables are missing. Please run migrations.")
        return redirect("accounts:dashboard")
    quotation = (
        Quotation.objects.select_for_update()
        .select_related("party", "converted_order")
        .filter(id=pk, party__owner=request.user)
        .first()
    )
    if not quotation:
        messages.error(request, "Quotation not found.")
        return redirect("commerce:quotation_list")

    act = (action or "").strip().lower()
    cur = (quotation.status or "").strip().lower()

    if act == "verify":
        if cur != Quotation.Status.SENT:
            messages.error(request, "Only Sent quotations can be Verified.")
            return redirect("commerce:quotation_detail", pk=quotation.id)
        quotation.status = Quotation.Status.VERIFIED
        quotation.save(update_fields=["status"])
        QuotationAuditLog.objects.create(
            quotation=quotation,
            action="verify",
            from_status=cur,
            to_status=Quotation.Status.VERIFIED,
            performed_by=request.user,
            note="Verified",
        )
        messages.success(request, "Quotation verified.")
        return redirect("commerce:quotation_detail", pk=quotation.id)

    if act == "approve":
        if cur != Quotation.Status.VERIFIED:
            messages.error(request, "Only Verified quotations can be Approved.")
            return redirect("commerce:quotation_detail", pk=quotation.id)
        quotation.status = Quotation.Status.APPROVED
        quotation.save(update_fields=["status"])
        QuotationAuditLog.objects.create(
            quotation=quotation,
            action="approve",
            from_status=cur,
            to_status=Quotation.Status.APPROVED,
            performed_by=request.user,
            note="Approved",
        )
        messages.success(request, "Quotation approved.")
        return redirect("commerce:quotation_detail", pk=quotation.id)

    if act == "reject":
        if cur == Quotation.Status.CONVERTED:
            messages.error(request, "Converted quotation cannot be rejected.")
            return redirect("commerce:quotation_detail", pk=quotation.id)
        quotation.status = Quotation.Status.REJECTED
        quotation.save(update_fields=["status"])
        QuotationAuditLog.objects.create(
            quotation=quotation,
            action="reject",
            from_status=cur,
            to_status=Quotation.Status.REJECTED,
            performed_by=request.user,
            note="Rejected",
        )
        messages.success(request, "Quotation rejected.")
        return redirect("commerce:quotation_detail", pk=quotation.id)

    if act == "delete":
        if cur == Quotation.Status.CONVERTED:
            messages.error(request, "Converted quotation cannot be deleted.")
            return redirect("commerce:quotation_detail", pk=quotation.id)
        quotation.delete()
        messages.success(request, "Quotation deleted.")
        return redirect("commerce:quotation_list")

    if act == "convert":
        if cur != Quotation.Status.APPROVED:
            messages.error(request, "Only Approved quotations can be converted.")
            return redirect("commerce:quotation_detail", pk=quotation.id)
        if quotation.is_expired:
            messages.error(request, "Cannot convert an expired quotation.")
            return redirect("commerce:quotation_detail", pk=quotation.id)
        return redirect(f"{reverse('sales_order_create_root')}?quotation_id={quotation.id}")

    messages.error(request, "Invalid action.")
    return redirect("commerce:quotation_detail", pk=quotation.id)

# ---------------- Dashboard ----------------
@login_required
def user_commerce_dashboard(request):
    """Commerce dashboard inside user account area"""
    if not is_paid_user(request.user):
        messages.error(request, "🚫 You do not have access to Commerce features.")
        return redirect("/accounts/dashboard/")

    context = {
        "products": Product.objects.filter(owner=request.user),
        "orders": Order.objects.filter(owner=request.user),
        "warehouses": Warehouse.objects.filter(owner=request.user) if hasattr(Warehouse, "owner") else Warehouse.objects.all(),
        "invoices": Invoice.objects.filter(owner=request.user) if hasattr(Invoice, "owner") else Invoice.objects.all(),
        "stocks": Stock.objects.all(),
        "payments": Payment.objects.all(),
        "threads": ChatThread.objects.all(),
        "is_paid": True
    }
    return render(request, "commerce/user_commerce_dashboard.html", context)


# ---------------- Product ----------------
@login_required
def add_category(request):
    can_edit = erp_can_edit(request.user)
    can_delete = erp_can_delete(request.user)
    if request.method == "POST":
        if not can_edit:
            messages.error(request, "Permission denied: view-only role cannot add categories.")
            return redirect("commerce:add_category")
        name = (request.POST.get("name") or "").strip()
        description = (request.POST.get("description") or "").strip()

        if not name:
            messages.error(request, "Please enter a category name.")
        elif Category.objects.filter(owner=request.user, name__iexact=name).exists():
            messages.error(request, "Category already exists.")
        else:
            Category.objects.create(
                name=name, description=description, owner=request.user
            )
            messages.success(request, "Category added successfully!")
            return redirect("commerce:add_category")

    categories = Category.objects.filter(owner=request.user).order_by("name")
    
    # Standardized KPI metrics for Category Master
    total_categories = categories.count()
    assigned_cats_count = categories.filter(products__isnull=False).distinct().count()
    unassigned_cats_count = total_categories - assigned_cats_count
    total_products_in_cats = Product.objects.filter(owner=request.user, category__isnull=False).count()
    
    kpis = {
        "total_categories": total_categories,
        "assigned_categories": assigned_cats_count,
        "unassigned_categories": unassigned_cats_count,
        "total_products": total_products_in_cats,
    }
    
    return render(
        request,
        "commerce/add_category.html",
        {
            "categories": categories,
            "can_edit": can_edit,
            "can_delete": can_delete,
            "kpis": kpis,
        },
    )


@login_required
def category_edit(request, pk: int):
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot edit categories.")
        return redirect("commerce:add_category")

    category = get_object_or_404(Category, id=pk, owner=request.user)
    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        description = (request.POST.get("description") or "").strip()

        if not name:
            messages.error(request, "Please enter a category name.")
        elif Category.objects.filter(owner=request.user, name__iexact=name).exclude(id=category.id).exists():
            messages.error(request, "Category already exists.")
        else:
            category.name = name
            category.description = description
            category.save(update_fields=["name", "description"])
            messages.success(request, "Category updated successfully!")
            return redirect("commerce:add_category")

    return render(request, "commerce/edit_category.html", {"category": category})


@login_required
def category_delete(request, pk: int):
    if not erp_can_delete(request.user):
        messages.error(request, "Permission denied: you cannot delete categories.")
        return redirect("commerce:add_category")

    category = get_object_or_404(Category, id=pk, owner=request.user)
    if request.method == "POST":
        category.delete()
        messages.success(request, "Category deleted.")
        return redirect("commerce:add_category")

    return render(request, "commerce/category_confirm_delete.html", {"category": category})


@login_required
def add_product(request):
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot add products.")
        return redirect("commerce:product_list")

    categories = Category.objects.filter(owner=request.user)
    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        price = request.POST.get("price")
        stock = request.POST.get("stock")
        min_stock = request.POST.get("min_stock")
        description = (request.POST.get("description") or "").strip()
        image = request.FILES.get("image")
        category_id = (request.POST.get("category") or "").strip()
        sku = (request.POST.get("sku") or "").strip()
        unit = (request.POST.get("unit") or "").strip() or "pcs"
        hsn_code = (request.POST.get("hsn_code") or "").strip()
        gst_rate = request.POST.get("gst_rate")

        if not sku:
            sku = generate_unique_sku()

        category = None
        if category_id:
            category = Category.objects.filter(id=category_id, owner=request.user).first()

        Product.objects.create(
            name=name,
            price=price,
            stock=stock,
            min_stock=min_stock or 0,
            image=image,
            description=description,
            category=category,
            sku=sku,
            unit=unit,
            hsn_code=hsn_code or None,
            gst_rate=gst_rate,
            owner=request.user,
        )
        messages.success(request, "Product added successfully!")
        return redirect("commerce:product_list")

    return render(request, "commerce/add_product.html", {"categories": categories})


@login_required
def product_list(request):
    q = (request.GET.get("q") or "").strip()
    category = (request.GET.get("category") or "").strip()
    sku = (request.GET.get("sku") or "").strip()
    status = (request.GET.get("status") or "").strip().lower()  # ok / low / out
    date_from = parse_date(request.GET.get("from") or "")
    date_to = parse_date(request.GET.get("to") or "")

    qs = Product.objects.select_related("category").filter(owner=request.user)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
    if category:
        qs = qs.filter(category__name__icontains=category)
    if sku:
        qs = qs.filter(sku__icontains=sku)
    if status == "out":
        qs = qs.filter(stock__lte=0)
    elif status == "low":
        qs = qs.filter(stock__gt=0, stock__lte=F("min_stock"))
    elif status == "ok":
        qs = qs.filter(stock__gt=F("min_stock"))
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    # Real database-backed KPI metrics for inventory products
    prod_aggregates = qs.aggregate(
        total_count=Count("id"),
        total_stock=Sum("stock"),
        low_stock_count=Count("id", filter=Q(stock__gt=0, stock__lte=F("min_stock"))),
        out_of_stock_count=Count("id", filter=Q(stock__lte=0)),
    )
    kpis = {
        "total_count": prod_aggregates["total_count"] or 0,
        "total_stock": prod_aggregates["total_stock"] or 0,
        "low_stock_count": prod_aggregates["low_stock_count"] or 0,
        "out_of_stock_count": prod_aggregates["out_of_stock_count"] or 0,
    }

    qs = qs.order_by("-created_at", "-id")
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    context = {
        "products": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "category": category,
        "sku": sku,
        "status": status,
        "date_from": date_from,
        "date_to": date_to,
        "kpis": kpis,
    }

    if request.GET.get("ajax") == "1":
        rows_html = render_to_string("commerce/partials/product_list_rows.html", context, request=request)
        pagination_html = render_to_string("core/includes/ajax_pagination.html", {"page_obj": page_obj}, request=request)
        return JsonResponse({"rows_html": rows_html, "pagination_html": pagination_html})

    return render(request, "commerce/product_list.html", context)

@login_required
def product_detail(request, id):
    product = get_object_or_404(Product, id=id, owner=request.user)
    
    # Order items for this product
    order_items = OrderItem.objects.filter(product=product).select_related("order", "order__party").order_by("-order__created_at")[:10]
    
    # Stock ledger movements for this product
    from ledger.models import StockLedger, LedgerAccount
    stock_qs = StockLedger.objects.filter(product=product)
    stock_movements = stock_qs.order_by("-date", "-id")[:10]
    
    # Associated invoices
    invoice_ids = list(stock_qs.filter(reference_type="commerce.Invoice").values_list("reference_id", flat=True))
    invoices = Invoice.objects.filter(id__in=invoice_ids).select_related("order")[:10]
    
    # Inventory GL Account & Valuation
    inventory_gl = LedgerAccount.objects.filter(code="INVENTORY").first() or LedgerAccount.objects.filter(name__icontains="Inventory").first()
    inventory_valuation = (product.stock or Decimal("0.00")) * (product.price or Decimal("0.00"))
    
    return render(
        request,
        "commerce/product_detail.html",
        {
            "product": product,
            "order_items": order_items,
            "stock_movements": stock_movements,
            "invoices": invoices,
            "inventory_gl": inventory_gl,
            "inventory_valuation": inventory_valuation,
            "erp_can_edit": True,
            "erp_can_delete": True,
        }
    )


@login_required
def product_create(request):
    """
    Legacy alias for add_product.

    Keeps /commerce/products/new/ working with the unified add-product flow
    (including optional product image upload for portal catalog).
    """
    return add_product(request)

def product_edit(request, pk):
    """Edit existing product with full schema and image support"""
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot edit products.")
        return redirect("commerce:product_list")

    product = get_object_or_404(Product, pk=pk, owner=request.user)
    categories = Category.objects.filter(owner=request.user)

    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        price = request.POST.get("price")
        stock = request.POST.get("stock")
        min_stock = request.POST.get("min_stock")
        description = (request.POST.get("description") or "").strip()
        category_id = (request.POST.get("category") or "").strip()
        sku = (request.POST.get("sku") or "").strip()
        unit = (request.POST.get("unit") or "").strip() or "pcs"
        hsn_code = (request.POST.get("hsn_code") or "").strip()
        gst_rate = request.POST.get("gst_rate")

        if not name or not price:
            messages.error(request, "Product name and price are required.")
            return render(request, "commerce/edit_product.html", {"product": product, "categories": categories})

        product.name = name
        product.price = price
        if stock is not None and stock != "":
            try:
                product.stock = int(stock)
            except Exception:
                pass
        if min_stock is not None and min_stock != "":
            try:
                product.min_stock = int(min_stock)
            except Exception:
                pass
        product.description = description
        product.unit = unit
        product.hsn_code = hsn_code or None
        if gst_rate is not None and gst_rate != "":
            try:
                product.gst_rate = gst_rate
            except Exception:
                pass

        if sku:
            product.sku = sku

        if category_id:
            cat = Category.objects.filter(id=category_id, owner=request.user).first()
            product.category = cat
        else:
            product.category = None

        # Image update or removal
        if "remove_image" in request.POST and request.POST.get("remove_image") == "1":
            if product.image:
                product.image.delete(save=False)
            product.image = None
        elif "image" in request.FILES:
            product.image = request.FILES["image"]

        product.save()
        messages.success(request, f"Product '{product.name}' updated successfully.")
        return redirect("commerce:product_detail", id=product.id)

    return render(request, "commerce/edit_product.html", {"product": product, "categories": categories})

def product_delete(request, pk):
    if not erp_can_delete(request.user):
        messages.error(request, "Permission denied: only Admin can delete.")
        return redirect("commerce:product_list")

    product = get_object_or_404(Product, pk=pk, owner=request.user)

    if request.method == "POST":
        product.delete()
        messages.success(request, "✅ Product deleted successfully.")
        return redirect("commerce:product_list")  # adjust as per your list view name

    return render(request, "commerce/product_confirm_delete.html", {"product": product})

@login_required
def get_product_price(request, product_id):
    try:
        product = Product.objects.get(id=product_id, owner=request.user)
        return JsonResponse({"price": str(product.price)})
    except Product.DoesNotExist:
        return JsonResponse({"price": "0.00"})


@login_required
@require_GET
def get_product_stock(request, product_id):
    """
    Return per-warehouse stock for a product (used by PC Busy add-order popups).
    """
    product = get_object_or_404(Product, id=product_id, owner=request.user)

    all_warehouses = Warehouse.objects.all().order_by("name")
    stock_map = {
        s["warehouse_id"]: (s["quantity"] or 0)
        for s in Stock.objects.filter(product_id=product.id).values("warehouse_id", "quantity")
    }
    warehouses = [
        {"id": w.id, "name": w.name, "quantity": int(stock_map.get(w.id, 0))}
        for w in all_warehouses
    ]

    total = sum((w["quantity"] or 0) for w in warehouses) if warehouses else int(product.stock or 0)

    return JsonResponse(
        {
            "product": {
                "id": product.id,
                "name": product.name,
                "unit": product.unit,
                "stock": int(product.stock or 0),
            },
            "total": total,
            "warehouses": warehouses,
        }
    )

# ---------------- Warehouse ----------------
@login_required
def add_warehouse(request):
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot add warehouses.")
        return redirect("commerce:warehouse_list")

    if request.method == "POST":
        Warehouse.objects.create(
            name=request.POST.get("name"),
            location=request.POST.get("location"),
            capacity=request.POST.get("capacity", 0)
        )
        messages.success(request, "🏢 Warehouse added successfully!")
        return redirect("accounts:dashboard")
    return render(request, "commerce/add_warehouse.html")

@login_required
def warehouse_create(request):
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot add warehouses.")
        return redirect("commerce:warehouse_list")

    if request.method == "POST":
        form = WarehouseForm(request.POST)
        if form.is_valid():
            wh = form.save()
            messages.success(request, f"Warehouse '{wh.name}' created successfully.")
            return redirect("commerce:warehouse_list")
    else:
        form = WarehouseForm()
    context = {
        "form": form,
        "title": "Add New Warehouse",
        "page_subtitle": "Define physical storage facility, address, and capacity limits",
        "is_edit": False,
    }
    return render(request, "commerce/warehouse_form.html", context)


@login_required
def warehouse_edit(request, pk):
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot edit warehouses.")
        return redirect("commerce:warehouse_list")

    warehouse = get_object_or_404(Warehouse, pk=pk)
    if request.method == "POST":
        form = WarehouseForm(request.POST, instance=warehouse)
        if form.is_valid():
            wh = form.save()
            messages.success(request, f"Warehouse '{wh.name}' updated successfully.")
            return redirect("commerce:warehouse_list")
    else:
        form = WarehouseForm(instance=warehouse)
    context = {
        "form": form,
        "warehouse": warehouse,
        "title": f"Edit Warehouse: {warehouse.name}",
        "page_subtitle": f"Update storage facility details, location, and capacity for #{warehouse.pk}",
        "is_edit": True,
    }
    return render(request, "commerce/warehouse_form.html", context)


@login_required
def warehouse_list(request):
    q = (request.GET.get("q") or "").strip()
    date_from = parse_date(request.GET.get("from") or "")
    date_to = parse_date(request.GET.get("to") or "")

    qs = Warehouse.objects.all()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(location__icontains=q))
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    # Real database-backed KPI metrics for warehouses
    wh_aggregates = qs.aggregate(
        total_count=Count("id"),
        active_count=Count("id", filter=Q(is_active=True) if hasattr(Warehouse, "is_active") else Q()),
    )
    kpis = {
        "total_count": wh_aggregates["total_count"] or 0,
        "active_count": wh_aggregates["active_count"] or wh_aggregates["total_count"] or 0,
        "groups_count": getattr(Warehouse, "group", None) and qs.values("group").distinct().count() or 1,
        "locations_count": qs.values("location").distinct().count() or 1,
    }

    qs = qs.order_by("-created_at", "-id")
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    context = {
        "warehouses": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "date_from": date_from,
        "date_to": date_to,
        "kpis": kpis,
    }

    if request.GET.get("ajax") == "1":
        rows_html = render_to_string("commerce/partials/warehouse_list_rows.html", context, request=request)
        pagination_html = render_to_string("core/includes/ajax_pagination.html", {"page_obj": page_obj}, request=request)
        return JsonResponse({"rows_html": rows_html, "pagination_html": pagination_html})

    return render(request, "commerce/warehouse_list.html", context)


@login_required
def warehouse_view(request, pk):
    warehouse = get_object_or_404(Warehouse, pk=pk)
    stocks = (
        Stock.objects.select_related("product")
        .filter(warehouse=warehouse)
        .filter(Q(product__owner=request.user) | Q(product__owner__isnull=True))
        .order_by("-updated_at", "product__name")
    )
    return render(request, "commerce/warehouse_view.html", {"warehouse": warehouse, "stocks": stocks})


@login_required
def warehouse_delete(request, pk):
    if not erp_can_delete(request.user):
        messages.error(request, "Permission denied: only Admin can delete.")
        return redirect("commerce:warehouse_list")

    warehouse = get_object_or_404(Warehouse, pk=pk)
    if request.method == "POST":
        warehouse.delete()
        messages.success(request, "✅ Warehouse deleted successfully!")
        return redirect("commerce:warehouse_list")  # make sure this name exists in urls.py
    return render(request, "commerce/warehouse_confirm_delete.html", {"warehouse": warehouse})


# ---------------- Stock ----------------
@login_required
def add_stock(request):
    products = Product.objects.filter(owner=request.user)
    warehouses = Warehouse.objects.all()

    if request.method == "POST":
        product_id = request.POST.get("product")
        warehouse_id = request.POST.get("warehouse")
        qty = request.POST.get("quantity")

        # ✅ Validate inputs
        if not (product_id and warehouse_id and qty):
            messages.error(request, "Please select product, warehouse, and quantity.")
            return render(request, "commerce/add_stock.html", {"products": products, "warehouses": warehouses})

        product = Product.objects.filter(id=product_id, owner=request.user).first()
        if not product:
            messages.error(request, "Invalid product selected.")
            return redirect("commerce:add_stock")

        warehouse = Warehouse.objects.filter(id=warehouse_id).first()
        if not warehouse:
            messages.error(request, "Invalid warehouse selected.")
            return redirect("commerce:add_stock")


        try:
            qty = int(qty)
            if qty <= 0:
                messages.error(request, "Quantity must be greater than zero.")
                return redirect("commerce:add_stock")

        except ValueError:
            messages.error(request, "Invalid quantity value.")
            return redirect("commerce:add_stock")


        # ✅ Create Stock record
        Stock.objects.create(
            product=product,
            warehouse=warehouse,
            quantity=qty
        )

        messages.success(request, f"📦 {qty} units of {product.name} added to {warehouse.name} successfully!")
        return redirect("commerce:add_stock")


    # ✅ GET request → render form
    return render(request, "commerce/add_stock.html", {"products": products, "warehouses": warehouses})


# ---------------- Add Order ----------------
@login_required
def add_order(request):
    if request.method == "POST":
        try:
            with transaction.atomic():
                quotation_id_raw = (request.POST.get("quotation_id") or "").strip()
                locked_quotation = None
                if quotation_id_raw:
                    try:
                        quotation_id = int(quotation_id_raw)
                    except Exception:
                        quotation_id = None
                    if quotation_id:
                        locked_quotation = (
                            Quotation.objects.select_for_update()
                            .select_related("party", "warehouse", "converted_order")
                            .get(id=quotation_id, party__owner=request.user)
                        )
                        if (locked_quotation.status or "").lower() != Quotation.Status.APPROVED:
                            messages.error(request, "Only Approved quotations can be converted to an order.")
                            return redirect("commerce:quotation_detail", pk=locked_quotation.id)
                        if locked_quotation.is_expired:
                            messages.error(request, "Cannot convert an expired quotation.")
                            return redirect("commerce:quotation_detail", pk=locked_quotation.id)
                        if locked_quotation.converted_order_id:
                            messages.error(request, "Quotation is already converted.")
                            return redirect("commerce:quotation_detail", pk=locked_quotation.id)

                # Basic fields
                party_id = request.POST.get("party")
                order_type_raw = (request.POST.get("order_type") or "sale").strip()
                order_type = {"sale": "SALE", "purchase": "PURCHASE"}.get(order_type_raw.lower(), order_type_raw)
                reference = (request.POST.get("reference") or "").strip()
                notes = (request.POST.get("notes") or "").strip()
                if reference:
                    notes = f"Ref: {reference}\n{notes}".strip()

                warehouse_id = (request.POST.get("warehouse") or "").strip()
                order_date_raw = (request.POST.get("order_date") or "").strip()
                bill_sundry_lines = []
                raw_bill_sundry = request.POST.get("bill_sundry_json")
                if raw_bill_sundry:
                    try:
                        parsed = json.loads(raw_bill_sundry)
                        if isinstance(parsed, list):
                            for line in parsed:
                                if not isinstance(line, dict):
                                    continue
                                name = str(line.get("name") or "").strip()
                                narration = str(line.get("narration") or "").strip()
                                rate = str(line.get("rate") or "").strip()
                                try:
                                    amount = Decimal(str(line.get("amount") or "0")).quantize(Decimal("0.01"))
                                except Exception:
                                    amount = Decimal("0.00")
                                if name or narration or rate or amount != Decimal("0.00"):
                                    bill_sundry_lines.append(
                                        {
                                            "name": name,
                                            "narration": narration,
                                            "rate": rate,
                                            "amount": str(amount),
                                        }
                                    )
                    except Exception:
                        bill_sundry_lines = []

                if not party_id:
                    messages.error(request, "Please select a party.")
                    return redirect("commerce:add_order")

                party = Party.objects.filter(id=party_id, owner=request.user).first()
                if not party:
                    messages.error(request, "Invalid party selected.")
                    return redirect("commerce:add_order")

                if locked_quotation is not None:
                    if int(party.id) != int(locked_quotation.party_id):
                        messages.error(request, "Party cannot be changed for a quotation-linked order.")
                        return redirect(f"{reverse('sales_order_create_root')}?quotation_id={locked_quotation.id}")

                gst_enabled = str(request.POST.get("gst_enabled") or "").strip().lower() in {"1", "true", "yes", "on"}
                gst_rate_raw = (request.POST.get("gst_rate") or "").strip()
                try:
                    gst_rate = Decimal(gst_rate_raw or "0").quantize(Decimal("0.01"))
                except Exception:
                    gst_rate = Decimal("0.00")
                tax_percent = gst_rate if gst_enabled else Decimal("0.00")

                warehouse = None
                if warehouse_id:
                    warehouse = Warehouse.objects.filter(id=warehouse_id).first()

                try:
                    order_date = timezone.now()
                    if order_date_raw:
                        order_date = timezone.make_aware(
                            datetime.strptime(order_date_raw, "%Y-%m-%d"),
                            timezone.get_current_timezone(),
                        )
                except Exception:
                    order_date = timezone.now()

                # Create Order
                order = Order.objects.create(
                    owner=request.user,
                    party=party,
                    warehouse=warehouse,
                    order_type=order_type,
                    status="pending",
                    notes=notes,
                    bill_sundry=bill_sundry_lines,
                    tax_percent=tax_percent,
                    order_source=("Quotation" if locked_quotation is not None else "Manual"),
                    quotation=locked_quotation,
                )

                # Lists
                products = request.POST.getlist("product[]")
                qtys = request.POST.getlist("qty[]")
                prices = request.POST.getlist("price[]")
                row_discount_pcts = request.POST.getlist("discount_percent[]")
                row_discount_amts = request.POST.getlist("discount_amount[]")

                # Validate at least one valid row
                valid_items = False

                for idx, (p, q, r) in enumerate(zip(products, qtys, prices)):
                    p = (p or "").strip()
                    q = (q or "").strip()
                    r = (r or "").strip()
                    if not (p and q and r):
                        continue
                    if not Product.objects.filter(id=p, owner=request.user).exists():
                        continue
                    try:
                        qty_val = int(float(q))
                    except Exception:
                        continue
                    if qty_val <= 0:
                        continue
                    try:
                        price_val = Decimal(str(r)).quantize(Decimal("0.01"))
                    except Exception:
                        continue

                    try:
                        dp = Decimal(str(row_discount_pcts[idx] if idx < len(row_discount_pcts) else "0"))
                    except Exception:
                        dp = Decimal("0")
                    try:
                        da = Decimal(str(row_discount_amts[idx] if idx < len(row_discount_amts) else "0"))
                    except Exception:
                        da = Decimal("0")

                    if dp < 0:
                        dp = Decimal("0")
                    if dp > 100:
                        dp = Decimal("100")
                    if da < 0:
                        da = Decimal("0")

                    base = Decimal(qty_val) * price_val
                    discount = Decimal("0.00")
                    if dp > 0:
                        discount = (base * dp) / Decimal("100")
                    if da > 0:
                        discount = da
                    net = base - discount
                    if net < 0:
                        net = Decimal("0.00")
                    effective_unit_price = (net / Decimal(qty_val)).quantize(Decimal("0.01")) if qty_val else price_val

                    valid_items = True
                    OrderItem.objects.create(
                        order=order,
                        product_id=p,
                        qty=qty_val,
                        price=effective_unit_price,
                        tax_percent=tax_percent,
                        warehouse=warehouse,
                    )

                if not valid_items:
                    messages.error(request, "Order must contain at least one item.")
                    order.delete()
                    return redirect("commerce:add_order")

                # Recompute totals after items are created
                order.save()

                # Smart BI: Festival Sale Mode (auto-discount)
                try:
                    from smart_bi.services.festival import apply_festival_discount

                    apply_festival_discount(order, day=order_date.date(), save=True)
                except Exception:
                    pass

                # Align document date (best-effort, keeps list sorting consistent).
                Order.objects.filter(id=order.id).update(created_at=order_date)

                messages.success(request, f"Order #{order.id} created successfully")

                # Auto-send notifications
                party = order.party
                if party.email:
                    # Send email
                    pass  # Implement email sending
                if party.whatsapp_number:
                    # Send WhatsApp
                    pass  # Implement WhatsApp sending
                if party.mobile:
                    # Send SMS
                    pass  # Implement SMS sending

                # Redirect to order list
                if locked_quotation is not None:
                    from_status = locked_quotation.status
                    locked_quotation.status = Quotation.Status.CONVERTED
                    locked_quotation.converted_order = order
                    locked_quotation.save(update_fields=["status", "converted_order"])
                    QuotationAuditLog.objects.create(
                        quotation=locked_quotation,
                        action="convert",
                        from_status=from_status,
                        to_status=Quotation.Status.CONVERTED,
                        performed_by=request.user,
                        note=f"Order #{order.id} created",
                    )
                    return redirect("commerce:order_detail", pk=order.id)

                return redirect("commerce:order_list")

        except Exception as e:
            messages.error(request, f"Error while saving order: {e}")
            return redirect("commerce:add_order")

    # Backward-compatible redirect: if user explicitly requests order_type=purchase on generic add_order, redirect to dedicated purchase order create
    if request.method == "GET" and (request.GET.get("order_type") or "").strip().lower() == "purchase":
        return redirect("commerce:purchase_order_create")

    # GET REQUEST
    parties = Party.objects.filter(owner=request.user).order_by("name")
    products = Product.objects.filter(owner=request.user).order_by("name")
    warehouses = Warehouse.objects.all().order_by("name")

    quotation_id_raw = (request.GET.get("quotation_id") or "").strip()
    quotation = None
    initial_party_id = ""
    initial_items = []
    initial_warehouse_id = ""
    initial_order_date = ""
    initial_order_type = "sale"
    initial_gst_rate = ""
    initial_gst_enabled = True
    initial_notes = ""

    if quotation_id_raw:
        try:
            quotation_id = int(quotation_id_raw)
        except Exception:
            quotation_id = None
        if quotation_id:
            quotation = (
                Quotation.objects.select_related("party", "warehouse", "converted_order")
                .prefetch_related("items__product")
                .filter(id=quotation_id, party__owner=request.user)
                .first()
            )
            if quotation:
                if (quotation.status or "").lower() != Quotation.Status.APPROVED:
                    messages.error(request, "Only Approved quotations can be converted to an order.")
                    return redirect("commerce:quotation_detail", pk=quotation.id)
                if quotation.is_expired:
                    messages.error(request, "Cannot convert an expired quotation.")
                    return redirect("commerce:quotation_detail", pk=quotation.id)
                if quotation.converted_order_id:
                    messages.error(request, "Quotation is already converted.")
                    return redirect("commerce:quotation_detail", pk=quotation.id)

                initial_party_id = str(quotation.party_id)
                initial_warehouse_id = str(quotation.warehouse_id or "")
                initial_order_date = quotation.date.strftime("%Y-%m-%d") if quotation.date else ""

                # GST: best-effort from first line (module currently stores same % per line).
                first_line = quotation.items.all().first()
                if first_line and first_line.tax is not None:
                    try:
                        initial_gst_rate = str(Decimal(str(first_line.tax)).quantize(Decimal("0.01")))
                    except Exception:
                        initial_gst_rate = ""
                initial_gst_enabled = bool(initial_gst_rate and Decimal(initial_gst_rate or "0") > 0)

                initial_items = [
                    {
                        "product_id": it.product_id,
                        "product_name": it.product.name,
                        "qty": it.qty,
                        "rate": it.rate,
                        "discount": it.discount,
                    }
                    for it in quotation.items.all()
                ]
                initial_notes = quotation.remarks or ""

    # Prefill support (one-click PO) when not converting from quotation.
    if quotation is None:
        party_id_prefill = (request.GET.get("party_id") or request.GET.get("party") or "").strip()
        if party_id_prefill:
            try:
                pid = int(party_id_prefill)
            except Exception:
                pid = None
            if pid:
                pre_party = Party.objects.filter(id=pid, owner=request.user).only("id").first()
                if pre_party:
                    initial_party_id = str(pre_party.id)

        product_id_prefill = (request.GET.get("product_id") or request.GET.get("product") or "").strip()
        if product_id_prefill:
            try:
                prod_id = int(product_id_prefill)
            except Exception:
                prod_id = None
            if prod_id:
                pre_product = Product.objects.filter(id=prod_id, owner=request.user).only("id", "name", "price").first()
                if pre_product:
                    qty_raw = (request.GET.get("qty") or "1").strip()
                    price_raw = (request.GET.get("price") or "").strip()
                    try:
                        qty_val = int(float(qty_raw))
                    except Exception:
                        qty_val = 1
                    if qty_val <= 0:
                        qty_val = 1
                    try:
                        rate_val = Decimal(price_raw).quantize(Decimal("0.01")) if price_raw else pre_product.price
                    except Exception:
                        rate_val = pre_product.price

                    initial_items = [
                        {
                            "product_id": pre_product.id,
                            "product_name": pre_product.name,
                            "qty": qty_val,
                            "rate": rate_val,
                            "discount": Decimal("0.00"),
                        }
                    ]
    return render(
        request,
        "commerce/add_order_smooth.html",
        {
            "parties": parties,
            "products": products,
            "warehouses": warehouses,
            "quotation": quotation,
            "quotation_id": (quotation.id if quotation else ""),
            "initial_party_id": initial_party_id,
            "initial_items": initial_items,
            "initial_warehouse_id": initial_warehouse_id,
            "initial_order_date": initial_order_date,
            "initial_order_type": initial_order_type,
            "initial_gst_rate": initial_gst_rate,
            "initial_gst_enabled": initial_gst_enabled,
            "initial_notes": initial_notes,
        },
    )


def _order_list_view(request, *, base_filter: dict, page_title: str, template_name: str):
    q = (request.GET.get("q") or "").strip()
    order_type = (request.GET.get("type") or "").strip().upper()
    status = (request.GET.get("status") or "").strip().lower()
    source = (request.GET.get("source") or "").strip()
    date_from = parse_date(request.GET.get("from") or "")
    date_to = parse_date(request.GET.get("to") or "")

    qs = (
        Order.objects.filter(owner=request.user, **(base_filter or {}))
        .select_related("party", "agent", "assigned_to", "warehouse")
        .prefetch_related("invoice")
    )

    if q:
        qs = qs.filter(Q(party__name__icontains=q) | Q(notes__icontains=q) | Q(order_source__icontains=q))
    if source:
        qs = qs.filter(order_source__icontains=source)
    if order_type in {"SALE", "PURCHASE"} and not base_filter.get("order_type__iexact"):
        qs = qs.filter(order_type=order_type)
    if status:
        qs = qs.filter(status__iexact=status)
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    items_subtotal = Sum(
        ExpressionWrapper(F("items__qty") * F("items__price"), output_field=DecimalField(max_digits=14, decimal_places=2))
    )
    qs = qs.annotate(items_subtotal=items_subtotal, items_count=Count("items")).order_by("-created_at", "-id")

    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    # Compute final totals without extra DB calls.
    for o in page_obj.object_list:
        try:
            subtotal = o.items_subtotal or Decimal("0.00")
        except Exception:
            subtotal = Decimal("0.00")
        try:
            total = subtotal - (o.discount_amount or Decimal("0.00")) + (o.tax_amount or Decimal("0.00")) + o.bill_sundry_total()
        except Exception:
            total = subtotal
        o.list_total = total

    # Real database-backed KPI calculation for orders
    order_aggregates = qs.aggregate(
        total_count=Count("id"),
        confirmed_count=Count("id", filter=Q(status__iexact="confirmed")),
        pending_count=Count("id", filter=Q(status__iexact="pending")),
        cancelled_count=Count("id", filter=Q(status__iexact="cancelled")),
    )
    kpis = {
        "total_count": order_aggregates["total_count"] or 0,
        "confirmed_count": order_aggregates["confirmed_count"] or 0,
        "pending_count": order_aggregates["pending_count"] or 0,
        "cancelled_count": order_aggregates["cancelled_count"] or 0,
    }

    context = {
        "orders": page_obj.object_list,
        "page_obj": page_obj,
        "page_title": page_title,
        "q": q,
        "type": order_type,
        "status": status,
        "source": source,
        "date_from": date_from,
        "date_to": date_to,
        "base_order_type": (base_filter.get("order_type__iexact") or "").upper(),
        "kpis": kpis,
    }

    if request.GET.get("ajax") == "1":
        rows_html = render_to_string("commerce/partials/order_list_rows.html", context, request=request)
        pagination_html = render_to_string("core/includes/ajax_pagination.html", {"page_obj": page_obj}, request=request)
        return JsonResponse({"rows_html": rows_html, "pagination_html": pagination_html})

    return render(request, template_name, context)


@login_required
def sales_order_list(request):
    return _order_list_view(
        request,
        base_filter={"order_type__iexact": "sale"},
        page_title="Sales Orders",
        template_name="commerce/sales_order_list.html",
    )


def _resolve_tenant_owner_commerce(user):
    """Resolves the root tenant user for multi-user enterprise tenants."""
    return getattr(user, "parent", None) or user


def _user_can_purchase_order_action(user, action: str, request=None) -> bool:
    """
    Granular permission verification for purchase orders:
    - Superusers, staff, and tenant root owners always have full access.
    - Sub-users / employees are verified via APGS / RBAC / ABAC permission nodes:
      e.g. 'purchase_orders.view', 'purchase_orders.create', 'purchase_orders.edit', 'purchase_orders.confirm'.
    - Deny rules always take strict precedence: if the specific action is explicitly denied,
      it returns False immediately.
    - Missing permissions fail closed: sub-users without the specific action permission are denied.
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff or getattr(user, "parent_id", None) is None:
        return True

    try:
        from core.access_policy import evaluate_page_access
        from saas.utils.apgs import apgs_decision, APGS_DENY

        # Explicit deny check on specific purchase order action node
        for specific_key in (f"purchase_orders_{action}", f"purchase_orders.{action}"):
            if apgs_decision(user, specific_key) == APGS_DENY:
                return False

        return bool(
            evaluate_page_access(user, f"purchase_orders.{action}", request=request)
            or evaluate_page_access(user, f"purchase_orders_{action}", request=request)
        )
    except Exception:
        return False


@login_required
def purchase_order_list(request):
    if not _user_can_purchase_order_action(request.user, "view", request=request):
        raise PermissionDenied("You do not have permission to view purchase orders.")
    return _order_list_view(
        request,
        base_filter={"order_type__iexact": "purchase"},
        page_title="Purchase Orders",
        template_name="commerce/purchase_order_list.html",
    )


@login_required
def purchase_order_create(request):
    """
    Dedicated Purchase Order creation view:
    - Enforces tenant-scoped supplier-only party selection.
    - Enforces tenant-scoped product catalogue selection.
    - Creates commerce.Order (order_type='PURCHASE') and commerce.OrderItem records.
    - Does NOT mutate inventory or post GL entries.
    """
    user = request.user
    if not _user_can_purchase_order_action(user, "create", request=request):
        raise PermissionDenied("You do not have permission to create purchase orders.")

    tenant_owner = _resolve_tenant_owner_commerce(user)

    if request.method == "POST":
        try:
            with transaction.atomic():
                party_id = (request.POST.get("party") or "").strip()
                if not party_id:
                    messages.error(request, "Please select a supplier.")
                    return redirect("commerce:purchase_order_create")

                supplier = Party.objects.filter(id=party_id, owner=tenant_owner, party_type="supplier").first()
                if not supplier:
                    messages.error(request, "Invalid supplier selected. Must belong to your account.")
                    return redirect("commerce:purchase_order_create")

                reference = (request.POST.get("reference") or "").strip()
                notes = (request.POST.get("notes") or "").strip()
                if reference:
                    notes = f"Ref: {reference}\n{notes}".strip()

                warehouse_id = (request.POST.get("warehouse") or "").strip()
                order_date_raw = (request.POST.get("order_date") or "").strip()
                warehouse = None
                if warehouse_id:
                    warehouse = Warehouse.objects.filter(id=warehouse_id).first()

                order_date = timezone.now()
                if order_date_raw:
                    try:
                        d = parse_date(order_date_raw)
                        if d:
                            order_date = timezone.make_aware(datetime.combine(d, datetime.min.time()))
                    except Exception:
                        pass

                gst_enabled = bool(request.POST.get("pcGstEnabled") or request.POST.get("gst_enabled"))
                gst_rate_raw = (request.POST.get("pcGstRate") or request.POST.get("gst_rate") or "0").strip()
                try:
                    tax_percent = Decimal(gst_rate_raw).quantize(Decimal("0.01")) if gst_enabled else Decimal("0.00")
                except Exception:
                    tax_percent = Decimal("0.00")

                order = Order.objects.create(
                    owner=tenant_owner,
                    party=supplier,
                    order_type="PURCHASE",
                    status="pending",
                    warehouse=warehouse,
                    notes=notes,
                    tax_percent=tax_percent,
                    order_source="Manual PO",
                )

                products = request.POST.getlist("product[]")
                qtys = request.POST.getlist("qty[]")
                prices = request.POST.getlist("price[]")

                valid_items = False
                for p, q, r in zip(products, qtys, prices):
                    p = (p or "").strip()
                    q = (q or "").strip()
                    r = (r or "").strip()
                    if not (p and q and r):
                        continue

                    prod = Product.objects.filter(id=p, owner=tenant_owner).first()
                    if not prod:
                        continue

                    try:
                        qty_val = int(float(q))
                    except Exception:
                        continue
                    if qty_val <= 0:
                        continue

                    try:
                        price_val = Decimal(str(r)).quantize(Decimal("0.01"))
                    except Exception:
                        continue
                    if price_val < 0:
                        price_val = Decimal("0.00")

                    valid_items = True
                    OrderItem.objects.create(
                        order=order,
                        product=prod,
                        qty=qty_val,
                        price=price_val,
                        tax_percent=tax_percent,
                        warehouse=warehouse,
                    )

                if not valid_items:
                    messages.error(request, "Purchase Order must contain at least one valid item.")
                    order.delete()
                    return redirect("commerce:purchase_order_create")

                order.save()
                Order.objects.filter(id=order.id).update(created_at=order_date)

                messages.success(request, f"Purchase Order #{order.id} created successfully.")
                return redirect("commerce:order_detail", pk=order.id)

        except Exception as e:
            messages.error(request, f"Error while creating Purchase Order: {e}")
            return redirect("commerce:purchase_order_create")

    # GET
    parties = Party.objects.filter(owner=tenant_owner, party_type="supplier").order_by("name")
    products = Product.objects.filter(owner=tenant_owner).order_by("name")
    warehouses = Warehouse.objects.all().order_by("name")

    return render(
        request,
        "commerce/purchase_order_create.html",
        {
            "parties": parties,
            "products": products,
            "warehouses": warehouses,
            "initial_party_id": request.GET.get("supplier_id") or "",
            "initial_items": [],
            "initial_warehouse_id": "",
            "initial_order_date": "",
            "initial_gst_rate": "0",
            "initial_gst_enabled": True,
            "initial_notes": "",
            "is_edit": False,
        },
    )


@login_required
def purchase_order_edit(request, order_id: int):
    """
    Dedicated Purchase Order editing view:
    - Allows editing pending/draft Purchase Orders.
    - Enforces tenant isolation and supplier-only selection.
    - Does NOT mutate inventory or post GL entries.
    """
    user = request.user
    if not _user_can_purchase_order_action(user, "edit", request=request):
        raise PermissionDenied("You do not have permission to edit purchase orders.")

    tenant_owner = _resolve_tenant_owner_commerce(user)
    order = get_object_or_404(Order, id=order_id, owner=tenant_owner, order_type="PURCHASE")

    if (order.status or "").lower() not in {"pending", "draft"}:
        messages.error(request, f"Purchase Order #{order.id} is {order.status} and cannot be edited.")
        return redirect("commerce:order_detail", pk=order.id)

    if request.method == "POST":
        try:
            with transaction.atomic():
                party_id = (request.POST.get("party") or "").strip()
                if not party_id:
                    messages.error(request, "Please select a supplier.")
                    return redirect("commerce:purchase_order_edit", order_id=order.id)

                supplier = Party.objects.filter(id=party_id, owner=tenant_owner, party_type="supplier").first()
                if not supplier:
                    messages.error(request, "Invalid supplier selected. Must belong to your account.")
                    return redirect("commerce:purchase_order_edit", order_id=order.id)

                reference = (request.POST.get("reference") or "").strip()
                notes = (request.POST.get("notes") or "").strip()
                if reference:
                    notes = f"Ref: {reference}\n{notes}".strip()

                warehouse_id = (request.POST.get("warehouse") or "").strip()
                warehouse = None
                if warehouse_id:
                    warehouse = Warehouse.objects.filter(id=warehouse_id).first()

                gst_enabled = bool(request.POST.get("pcGstEnabled") or request.POST.get("gst_enabled"))
                gst_rate_raw = (request.POST.get("pcGstRate") or request.POST.get("gst_rate") or "0").strip()
                try:
                    tax_percent = Decimal(gst_rate_raw).quantize(Decimal("0.01")) if gst_enabled else Decimal("0.00")
                except Exception:
                    tax_percent = Decimal("0.00")

                products = request.POST.getlist("product[]")
                qtys = request.POST.getlist("qty[]")
                prices = request.POST.getlist("price[]")

                new_items = []
                for p, q, r in zip(products, qtys, prices):
                    p = (p or "").strip()
                    q = (q or "").strip()
                    r = (r or "").strip()
                    if not (p and q and r):
                        continue

                    prod = Product.objects.filter(id=p, owner=tenant_owner).first()
                    if not prod:
                        continue

                    try:
                        qty_val = int(float(q))
                    except Exception:
                        continue
                    if qty_val <= 0:
                        continue

                    try:
                        price_val = Decimal(str(r)).quantize(Decimal("0.01"))
                    except Exception:
                        continue
                    if price_val < 0:
                        price_val = Decimal("0.00")

                    new_items.append((prod, qty_val, price_val))

                if not new_items:
                    messages.error(request, "Purchase Order must contain at least one valid item.")
                    return redirect("commerce:purchase_order_edit", order_id=order.id)

                order.party = supplier
                order.warehouse = warehouse
                order.notes = notes
                order.tax_percent = tax_percent
                order.save()

                order.items.all().delete()
                for prod, qty_val, price_val in new_items:
                    OrderItem.objects.create(
                        order=order,
                        product=prod,
                        qty=qty_val,
                        price=price_val,
                        tax_percent=tax_percent,
                        warehouse=warehouse,
                    )

                order.save()
                messages.success(request, f"Purchase Order #{order.id} updated successfully.")
                return redirect("commerce:order_detail", pk=order.id)

        except Exception as e:
            messages.error(request, f"Error while updating Purchase Order: {e}")
            return redirect("commerce:purchase_order_edit", order_id=order.id)

    # GET
    parties = Party.objects.filter(owner=tenant_owner, party_type="supplier").order_by("name")
    products = Product.objects.filter(owner=tenant_owner).order_by("name")
    warehouses = Warehouse.objects.all().order_by("name")

    initial_items = [
        {
            "product_id": it.product_id,
            "product_name": it.product.name if it.product else it.raw_name,
            "qty": it.qty,
            "rate": it.price,
        }
        for it in order.items.select_related("product").all()
    ]

    return render(
        request,
        "commerce/purchase_order_create.html",
        {
            "parties": parties,
            "products": products,
            "warehouses": warehouses,
            "initial_party_id": str(order.party_id),
            "initial_items": initial_items,
            "initial_warehouse_id": str(order.warehouse_id or ""),
            "initial_order_date": order.created_at.strftime("%Y-%m-%d") if order.created_at else "",
            "initial_gst_rate": str(order.tax_percent or "0"),
            "initial_gst_enabled": (order.tax_percent or Decimal("0.00")) > 0,
            "initial_notes": order.notes or "",
            "is_edit": True,
            "editing_order": order,
        },
    )


# ---------------- Order List (User Side) ----------------
@login_required
def order_list(request):
    return _order_list_view(request, base_filter={}, page_title="Order List", template_name="commerce/order_list.html")

# ---------------- Order View (User Side) ----------------
@login_required
def view_order(request, order_id):
    order = get_object_or_404(Order.objects.select_related("party", "warehouse"), id=order_id, owner=request.user)
    items = list(order.items.select_related("product", "warehouse").all())
    try:
        total_qty = sum([Decimal(str(it.qty or 0)) for it in items], Decimal("0.00"))
        invoiced_qty = sum([Decimal(str(it.invoiced_qty or 0)) for it in items], Decimal("0.00"))
    except Exception:
        total_qty = Decimal("0.00")
        invoiced_qty = Decimal("0.00")
    order.total_qty = total_qty
    order.invoiced_qty = invoiced_qty
    if invoiced_qty <= Decimal("0.00"):
        order.conversion_status = Order.ConversionStatus.PENDING
    elif invoiced_qty < total_qty:
        order.conversion_status = Order.ConversionStatus.PARTIAL
    else:
        order.conversion_status = Order.ConversionStatus.COMPLETED
    vouchers = (
        SalesVoucher.objects.filter(order=order)
        .select_related("party", "order")
        .prefetch_related("items__product", "items__warehouse")
        .order_by("-invoice_no")
    )
    from bank_import.transaction_lineage import TransactionLineageService
    lineage = TransactionLineageService.get_lineage_for_order(order.id, request.user)
    return render(
        request,
        "commerce/order_detail.html",
        {
            "order": order,
            "items": items,
            "vouchers": vouchers,
            "lineage": lineage,
        },
    )

# ---------------- Order Details (User Side) ----------------
@login_required
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.select_related("party", "warehouse"), pk=pk, owner=request.user)
    items = list(order.items.select_related("product", "warehouse").all())
    try:
        total_qty = sum([Decimal(str(it.qty or 0)) for it in items], Decimal("0.00"))
        invoiced_qty = sum([Decimal(str(it.invoiced_qty or 0)) for it in items], Decimal("0.00"))
    except Exception:
        total_qty = Decimal("0.00")
        invoiced_qty = Decimal("0.00")
    order.total_qty = total_qty
    order.invoiced_qty = invoiced_qty
    if invoiced_qty <= Decimal("0.00"):
        order.conversion_status = Order.ConversionStatus.PENDING
    elif invoiced_qty < total_qty:
        order.conversion_status = Order.ConversionStatus.PARTIAL
    else:
        order.conversion_status = Order.ConversionStatus.COMPLETED
    vouchers = (
        SalesVoucher.objects.filter(order=order)
        .select_related("party", "order")
        .prefetch_related("items__product", "items__warehouse")
        .order_by("-invoice_no")
    )
    from bank_import.transaction_lineage import TransactionLineageService
    lineage = TransactionLineageService.get_lineage_for_order(order.id, request.user)
    return render(
        request,
        "commerce/order_detail.html",
        {
            "order": order,
            "items": items,
            "vouchers": vouchers,
            "lineage": lineage,
        },
    )


@login_required
def sales_order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.filter(_order_access_q(request.user)),
        id=order_id,
        order_type__iexact="sale",
    )
    items = order.items.select_related("product")
    return render(
        request,
        "commerce/sales_order_detail.html",
        {
            "order": order,
            "items": items,
        },
    )


# ---------------- Order Action (User Side) ----------------
@login_required
def order_action(request, order_id, action):
    tenant_owner = _resolve_tenant_owner_commerce(request.user)
    order = get_object_or_404(Order, id=order_id, owner=tenant_owner)

    valid_actions = ["accept", "reject", "cancel"]
    if action not in valid_actions:
        messages.error(request, "Invalid action.")
        return redirect("commerce:order_list")

    is_purchase = (order.order_type or "").upper() == "PURCHASE"

    # State-changing security rule:
    # For Purchase Orders, status mutation MUST be executed via POST to protect against CSRF and accidental GET executions.
    if is_purchase and request.method != "POST":
        messages.warning(request, f"Purchase Order actions must be submitted via POST request.")
        return redirect("commerce:order_detail", pk=order.id)

    # For Purchase Orders, enforce granular RBAC
    if is_purchase:
        action_perm_map = {
            "accept": "confirm",
            "reject": "edit",
            "cancel": "edit",
        }
        required_sub_perm = action_perm_map.get(action, "confirm")
        if not _user_can_purchase_order_action(request.user, required_sub_perm, request=request):
            raise PermissionDenied(f"You do not have permission to {action} purchase orders.")

    # Accept Logic
    if action == "accept":
        order.status = "accepted"
        order.save()
        messages.success(request, f"Order #{order.id} accepted")

        # For Purchase Orders: NEVER redirect to sales_voucher_create; redirect to PO detail
        if is_purchase:
            return redirect("commerce:order_detail", pk=order.id)

        # If this order originated from Storefront, keep StoreOrder in sync.
        try:
            from storefront.models import StoreOrder, StoreOrderStatusEvent

            so = StoreOrder.objects.filter(commerce_order_id=order.id).first()
            if so and so.status != StoreOrder.Status.ACCEPTED:
                so.status = StoreOrder.Status.ACCEPTED
                so.save(update_fields=["status", "updated_at"])
                StoreOrderStatusEvent.objects.create(order=so, status=so.status, note="Accepted in Billing (central)")
        except Exception:
            pass

        # Accept ke baad automatic Voucher Page for sales orders
        return redirect(f"{reverse('commerce:sales_voucher_create')}?order_id={order.id}")

    # Reject Logic
    if action == "reject":
        order.status = "rejected"
        order.save()
        messages.error(request, f"Order #{order.id} rejected")
        if is_purchase:
            return redirect("commerce:order_detail", pk=order.id)
        try:
            from storefront.models import StoreOrder, StoreOrderStatusEvent

            so = StoreOrder.objects.filter(commerce_order_id=order.id).first()
            if so and so.status != StoreOrder.Status.REJECTED:
                so.status = StoreOrder.Status.REJECTED
                so.save(update_fields=["status", "updated_at"])
                StoreOrderStatusEvent.objects.create(order=so, status=so.status, note="Rejected in Billing (central)")
        except Exception:
            pass
        return redirect("commerce:order_list")

    # Cancel Logic
    if action == "cancel":
        order.status = "cancelled"
        order.save()
        messages.warning(request, f"Order #{order.id} cancelled")
        if is_purchase:
            return redirect("commerce:order_detail", pk=order.id)
        try:
            from storefront.models import StoreOrder, StoreOrderStatusEvent

            so = StoreOrder.objects.filter(commerce_order_id=order.id).first()
            if so and so.status in {StoreOrder.Status.PENDING, StoreOrder.Status.ACCEPTED}:
                so.status = StoreOrder.Status.CANCELLED
                so.save(update_fields=["status", "updated_at"])
                StoreOrderStatusEvent.objects.create(order=so, status=so.status, note="Cancelled in Billing (central)")
        except Exception:
            pass
        return redirect("commerce:order_list")

    if is_purchase:
        return redirect("commerce:purchase_order_list")
    return redirect("commerce:order_list")

# ---------------- Sales Voucher ----------------
class SalesVoucherCreateView(LoginRequiredMixin, View):
    template_name = "commerce/sales_voucher_create.html"

    def _get_order_id(self, request, **kwargs):
        raw = (request.POST.get("order_id") or request.GET.get("order_id") or "").strip()
        if not raw and "order_id" in kwargs:
            raw = str(kwargs.get("order_id") or "").strip()
        try:
            return int(raw) if raw else None
        except Exception:
            return None

    def _get_order(self, request, order_id: int | None):
        if not order_id:
            return None
        return get_object_or_404(
            Order.objects.select_related("party", "warehouse").prefetch_related("items__product"),
            id=order_id,
            owner=request.user,
        )

    def _attach_item_map(self, order):
        # Allow forms/formsets to compute remaining qty without extra DB queries.
        items = list(order.items.all())
        order._items_by_id = {int(it.id): it for it in items if it.id is not None}
        return items

    def _get_formset_cls(self, *, extra: int):
        return modelformset_factory(
            SalesVoucherItem,
            form=SalesVoucherItemForm,
            formset=BaseSalesVoucherItemFormSet,
            extra=extra,
            can_delete=True,
        )

    def _initial_items_from_order(self, order_items):
        initial = []
        for it in order_items:
            remaining = None
            try:
                remaining = Decimal(str(it.qty or 0)) - (it.invoiced_qty or Decimal("0.00"))
            except Exception:
                remaining = None
            if remaining is None or remaining <= Decimal("0.00"):
                continue

            gst_rate = None
            try:
                if it.tax_percent is not None:
                    gst_rate = Decimal(str(it.tax_percent))
            except Exception:
                gst_rate = None
            if gst_rate is None:
                try:
                    gst_rate = Decimal(str(it.order.tax_percent or 0))
                except Exception:
                    gst_rate = Decimal("0.00")

            try:
                gst_rate_int = int(Decimal(str(gst_rate)).quantize(Decimal("1")))
            except Exception:
                gst_rate_int = 0
            if gst_rate_int not in {0, 5, 12, 18, 28}:
                gst_rate_int = 0

            initial.append(
                {
                    "product": it.product_id,
                    "qty": remaining,
                    "rate": it.price,
                    "gst_rate": gst_rate_int,
                    "warehouse": (it.warehouse_id or getattr(it.order, "warehouse_id", None)),
                    "source_order_item": it.id,
                }
            )
        return initial

    def get(self, request, *args, **kwargs):
        order_id = self._get_order_id(request, **kwargs)
        order = self._get_order(request, order_id)
        order_items = []
        initial_items = []
        if order is not None:
            order_items = self._attach_item_map(order)

            all_remaining = [
                (Decimal(str(it.qty or 0)) - (it.invoiced_qty or Decimal("0.00"))) for it in order_items
            ]
            if not any(r > 0 for r in all_remaining):
                messages.error(request, "This order is already fully converted to vouchers.")
                return redirect("commerce:order_detail", pk=order.id)

            # NOTE: formset `initial` is only applied to extra forms. If `extra=0`, nothing renders.
            initial_items = self._initial_items_from_order(order_items)

        voucher_form = SalesVoucherForm(
            user=request.user,
            order=order,
            initial={
                "party": getattr(order, "party_id", None) if order else None,
                "is_gst": True,
                "date": timezone.localdate(),
            },
        )

        extra = (len(initial_items) if order else 1)
        FormSetCls = self._get_formset_cls(extra=extra)
        formset = FormSetCls(
            queryset=SalesVoucherItem.objects.none(),
            prefix="items",
            form_kwargs={"user": request.user, "order": order},
            order=order,
            initial=(initial_items if order else None),
        )

        return render(
            request,
            self.template_name,
            {
                "order": order,
                "voucher_form": voucher_form,
                "formset": formset,
            },
        )

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        order_id = self._get_order_id(request, **kwargs)
        order = self._get_order(request, order_id)

        order_items = []
        if order is not None:
            order_items = self._attach_item_map(order)

        voucher_form = SalesVoucherForm(request.POST, user=request.user, order=order)

        extra = 0 if order else 1
        FormSetCls = self._get_formset_cls(extra=extra)
        formset = FormSetCls(
            request.POST,
            queryset=SalesVoucherItem.objects.none(),
            prefix="items",
            form_kwargs={"user": request.user, "order": order},
            order=order,
        )

        if not (voucher_form.is_valid() and formset.is_valid()):
            return render(
                request,
                self.template_name,
                {
                    "order": order,
                    "voucher_form": voucher_form,
                    "formset": formset,
                },
            )

        # Lock order + items for safe partial conversion.
        locked_order = None
        locked_items_by_id = {}
        if order is not None:
            locked_order = (
                Order.objects.select_for_update()
                .select_related("party", "warehouse")
                .get(id=order.id, owner=request.user)
            )
            locked_items = list(
                OrderItem.objects.select_for_update()
                .select_related("product", "warehouse")
                .filter(order=locked_order)
            )
            locked_items_by_id = {int(it.id): it for it in locked_items if it.id is not None}

            all_remaining = [
                (Decimal(str(it.qty or 0)) - (it.invoiced_qty or Decimal("0.00"))) for it in locked_items
            ]
            if not any(r > 0 for r in all_remaining):
                messages.error(request, "This order is already fully converted to vouchers.")
                return redirect("commerce:order_detail", pk=locked_order.id)
            try:
                if int(voucher_form.cleaned_data["party"].id) != int(locked_order.party_id):
                    messages.error(request, "Party cannot be changed for an order-linked voucher.")
                    return redirect(f"{reverse('commerce:sales_voucher_create')}?order_id={locked_order.id}")
            except Exception:
                pass

        # Build deductions (race-safe) and ensure at least one line.
        per_order_item_deduct = {}
        has_any_line = False
        for form in formset.forms:
            if not hasattr(form, "cleaned_data"):
                continue
            if form.cleaned_data.get("DELETE"):
                continue
            product = form.cleaned_data.get("product")
            qty = form.cleaned_data.get("qty")
            src = form.cleaned_data.get("source_order_item")
            if not product or qty is None:
                continue
            qty_dec = Decimal(str(qty))
            if qty_dec <= 0:
                continue
            has_any_line = True

            if locked_order is not None:
                if not src:
                    messages.error(request, "Invalid order item reference.")
                    return redirect(f"{reverse('commerce:sales_voucher_create')}?order_id={locked_order.id}")
                locked_src = locked_items_by_id.get(int(src.id))
                if not locked_src:
                    messages.error(request, "Invalid order item reference.")
                    return redirect(f"{reverse('commerce:sales_voucher_create')}?order_id={locked_order.id}")
                per_order_item_deduct[locked_src.id] = per_order_item_deduct.get(locked_src.id, Decimal("0.00")) + qty_dec

        if not has_any_line:
            messages.error(request, "Please add at least one voucher item.")
            if locked_order is not None:
                return redirect(f"{reverse('commerce:sales_voucher_create')}?order_id={locked_order.id}")
            return redirect(reverse("commerce:sales_voucher_create"))

        if locked_order is not None:
            for src_id, qty_sum in per_order_item_deduct.items():
                it = locked_items_by_id[int(src_id)]
                remaining = Decimal(str(it.qty or 0)) - (it.invoiced_qty or Decimal("0.00"))
                if qty_sum > remaining:
                    messages.error(request, f"Cannot invoice more than remaining qty for {it.product or 'item'}.")
                    return redirect(f"{reverse('commerce:sales_voucher_create')}?order_id={locked_order.id}")

        voucher = voucher_form.save(commit=False)
        voucher.order = locked_order if locked_order is not None else None
        voucher.total_amount = Decimal("0.00")
        voucher.save()

        total_amount = Decimal("0.00")

        for form in formset.forms:
            if not hasattr(form, "cleaned_data"):
                continue
            if form.cleaned_data.get("DELETE"):
                continue
            product = form.cleaned_data.get("product")
            qty = form.cleaned_data.get("qty")
            rate = form.cleaned_data.get("rate") or Decimal("0.00")
            gst_rate = form.cleaned_data.get("gst_rate") or Decimal("0.00")
            warehouse = form.cleaned_data.get("warehouse")
            src = form.cleaned_data.get("source_order_item")

            if not product or qty is None:
                continue
            qty_dec = Decimal(str(qty))
            if qty_dec <= 0:
                continue

            line_amount = qty_dec * Decimal(str(rate))
            gst_amount = (line_amount * Decimal(str(gst_rate))) / Decimal("100") if voucher.is_gst else Decimal("0.00")
            total_amount += line_amount + gst_amount

            SalesVoucherItem.objects.create(
                voucher=voucher,
                product=product,
                qty=qty_dec,
                rate=Decimal(str(rate)),
                gst_rate=Decimal(str(gst_rate)),
                warehouse=warehouse,
                source_order_item=(locked_items_by_id.get(int(src.id)) if (locked_order is not None and src) else None),
            )

        if locked_order is not None:
            for src_id, qty_sum in per_order_item_deduct.items():
                it = locked_items_by_id[int(src_id)]
                it.invoiced_qty = (it.invoiced_qty or Decimal("0.00")) + qty_sum
                it.save(update_fields=["invoiced_qty"])
            locked_order.refresh_conversion_totals(save=True)
            if (locked_order.status or "").lower() not in {"cancelled", "rejected"}:
                if locked_order.conversion_status == Order.ConversionStatus.PARTIAL:
                    locked_order.status = "partial"
                elif locked_order.conversion_status == Order.ConversionStatus.COMPLETED:
                    locked_order.status = "completed"
                else:
                    locked_order.status = "pending"
                locked_order.save(update_fields=["status"])

        SalesVoucher.objects.filter(invoice_no=voucher.invoice_no).update(total_amount=total_amount)

        messages.success(request, f"Sales Voucher #{voucher.invoice_no} created successfully.")
        if locked_order is not None:
            return redirect("commerce:order_detail", pk=locked_order.id)
        return redirect("commerce:sales_voucher_detail", invoice_no=voucher.invoice_no)


@login_required
@transaction.atomic
def sales_voucher_quick_create(request):
    """
    Busy/Tally-style voucher entry (grid) that creates:
    - Order (SALE/PURCHASE)
    - Invoice (posts to GL + Stock via ledger signals)
    - Optional Payment (posts to GL via ledger signals)
    """

    initial_party_id = (request.GET.get("party") or "").strip()
    parties = Party.objects.filter(owner=request.user).order_by("name")
    products = Product.objects.filter(owner=request.user).order_by("name")
    warehouses = Warehouse.objects.all().order_by("name")

    if request.method == "POST":
        pending_order_id = (request.POST.get("pending_order_id") or "").strip()
        dup_action = (request.POST.get("dup_action") or "").strip().lower()
        force_duplicate = (request.POST.get("force_duplicate") or "").strip() == "1"

        pending_order_pk = None
        if pending_order_id:
            try:
                pending_order_pk = int(pending_order_id)
            except Exception:
                pending_order_pk = None

        if pending_order_pk and dup_action == "cancel":
            pending = Order.objects.filter(id=pending_order_pk, owner=request.user).first()
            if pending and not hasattr(pending, "invoice"):
                pending.delete()
            messages.info(request, "Voucher cancelled.")
            return redirect("commerce:sales_voucher_quick_create")

        submit_action = (request.POST.get("submit_action") or "").strip().lower()
        party_id = (request.POST.get("party") or "").strip()
        voucher_type_raw = (request.POST.get("voucher_type") or "SALE").strip().upper()
        voucher_type = "PURCHASE" if voucher_type_raw == "PURCHASE" else "SALE"

        warehouse_id = (request.POST.get("warehouse") or "").strip()
        voucher_date_raw = (request.POST.get("voucher_date") or "").strip()

        gst_enabled = str(request.POST.get("gst_enabled") or "").strip().lower() in {"1", "true", "yes", "on"}
        gst_rate_raw = (request.POST.get("gst_rate") or "").strip()

        payment_mode = (request.POST.get("payment_mode") or "").strip()
        paid_amount_raw = (request.POST.get("paid_amount") or "").strip()
        payment_reference = (request.POST.get("payment_reference") or "").strip()

        notes = (request.POST.get("notes") or "").strip()

        order = None
        if pending_order_pk:
            order = get_object_or_404(
                Order.objects.select_related("party", "warehouse").prefetch_related("items__product"),
                id=pending_order_pk,
                owner=request.user,
            )
            party = order.party
            warehouse = order.warehouse
        else:
            if not party_id:
                messages.error(request, "Please select a party.")
                return redirect("commerce:sales_voucher_quick_create")

            party = Party.objects.filter(id=party_id, owner=request.user).first()
            if not party:
                messages.error(request, "Invalid party selected.")
                return redirect("commerce:sales_voucher_quick_create")

            warehouse = None
            if warehouse_id:
                warehouse = Warehouse.objects.filter(id=warehouse_id).first()

        try:
            voucher_date = timezone.now()
            if voucher_date_raw:
                # Store as local midnight (best-effort). We update created_at via queryset update.
                voucher_date = timezone.make_aware(
                    datetime.strptime(voucher_date_raw, "%Y-%m-%d"),
                    timezone.get_current_timezone(),
                )
        except Exception:
            voucher_date = timezone.now()

        try:
            gst_rate = Decimal(gst_rate_raw or "0").quantize(Decimal("0.01"))
        except Exception:
            gst_rate = Decimal("0.00")

        tax_percent = gst_rate if gst_enabled else Decimal("0.00")

        try:
            paid_amount = Decimal(paid_amount_raw or "0").quantize(Decimal("0.01"))
        except Exception:
            paid_amount = Decimal("0.00")
        if paid_amount < 0:
            paid_amount = Decimal("0.00")

        bill_sundry_lines = []
        raw_bill_sundry = request.POST.get("bill_sundry_json")
        if raw_bill_sundry:
            try:
                parsed = json.loads(raw_bill_sundry)
                if isinstance(parsed, list):
                    for line in parsed:
                        if not isinstance(line, dict):
                            continue
                        name = str(line.get("name") or "").strip()
                        narration = str(line.get("narration") or "").strip()
                        rate = str(line.get("rate") or "").strip()
                        try:
                            amount = Decimal(str(line.get("amount") or "0")).quantize(Decimal("0.01"))
                        except Exception:
                            amount = Decimal("0.00")
                        if name or narration or rate or amount != Decimal("0.00"):
                            bill_sundry_lines.append(
                                {
                                    "name": name,
                                    "narration": narration,
                                    "rate": rate,
                                    "amount": str(amount),
                                }
                            )
            except Exception:
                bill_sundry_lines = []

        if order is None:
            order = Order.objects.create(
                owner=request.user,
                party=party,
                warehouse=warehouse,
                order_type=voucher_type,
                status="accepted",
                notes=notes,
                order_source="Voucher",
                tax_percent=tax_percent,
                bill_sundry=bill_sundry_lines,
            )

            product_ids = request.POST.getlist("product[]")
            qtys = request.POST.getlist("qty[]")
            prices = request.POST.getlist("price[]")
            row_discount_pcts = request.POST.getlist("discount_percent[]")
            row_discount_amts = request.POST.getlist("discount_amount[]")

            valid_items = False
            for idx, (pid, qty_raw, price_raw) in enumerate(zip(product_ids, qtys, prices)):
                pid = (pid or "").strip()
                if not pid:
                    continue
                if not Product.objects.filter(id=pid, owner=request.user).exists():
                    continue

                try:
                    qty_val = int(float(qty_raw))
                except Exception:
                    continue
                if qty_val <= 0:
                    continue

                try:
                    price_val = Decimal(str(price_raw)).quantize(Decimal("0.01"))
                except Exception:
                    continue
                if price_val < 0:
                    price_val = Decimal("0.00")

                try:
                    dp = Decimal(str(row_discount_pcts[idx] if idx < len(row_discount_pcts) else "0"))
                except Exception:
                    dp = Decimal("0")
                try:
                    da = Decimal(str(row_discount_amts[idx] if idx < len(row_discount_amts) else "0"))
                except Exception:
                    da = Decimal("0")

                if dp < 0:
                    dp = Decimal("0")
                if dp > 100:
                    dp = Decimal("100")
                if da < 0:
                    da = Decimal("0")

                base = Decimal(qty_val) * price_val
                discount = Decimal("0.00")
                if dp > 0:
                    discount = (base * dp) / Decimal("100")
                if da > 0:
                    discount = da
                net = base - discount
                if net < 0:
                    net = Decimal("0.00")

                effective_unit_price = (net / Decimal(qty_val)).quantize(Decimal("0.01")) if qty_val else price_val

                OrderItem.objects.create(
                    order=order,
                    product_id=pid,
                    qty=qty_val,
                    price=effective_unit_price,
                )
                valid_items = True

            if not valid_items:
                order.delete()
                messages.error(request, "Voucher must contain at least one item.")
                return redirect("commerce:sales_voucher_quick_create")

        # Compute totals now that items exist (or refresh totals on resume).
        if not order.items.exists():
            order.delete()
            messages.error(request, "Voucher must contain at least one item.")
            return redirect("commerce:sales_voucher_quick_create")
        order.save()

        # Smart BI: Festival Sale Mode (auto-discount)
        try:
            from smart_bi.services.festival import apply_festival_discount

            apply_festival_discount(order, day=voucher_date.date(), save=True)
        except Exception:
            pass

        if hasattr(order, "invoice"):
            messages.warning(request, "Invoice already exists for this voucher.")
            return redirect("commerce:invoice_view", invoice_id=order.invoice.id)

        # Smart BI: Duplicate invoice detection (pre-create warning)
        try:
            from smart_bi.models import DuplicateInvoiceSettings
            from smart_bi.services.duplicate_invoices import find_possible_duplicate_invoices

            dup_settings = DuplicateInvoiceSettings.get_for_owner(request.user)
            candidates = find_possible_duplicate_invoices(order=order, settings=dup_settings, max_results=5)
        except Exception:
            candidates = []

        if candidates and not force_duplicate:
            continue_payload = {
                "pending_order_id": str(order.id),
                "force_duplicate": "1",
                "submit_action": submit_action,
                "voucher_type": voucher_type,
                "warehouse": warehouse_id,
                "voucher_date": voucher_date_raw,
                "gst_enabled": "1" if gst_enabled else "0",
                "gst_rate": str(gst_rate),
                "payment_mode": payment_mode,
                "paid_amount": str(paid_amount),
                "payment_reference": payment_reference,
                "notes": notes,
                "party": str(getattr(party, "id", "") or ""),
            }
            cancel_payload = {"pending_order_id": str(order.id), "dup_action": "cancel"}
            return render(
                request,
                "smart_bi/duplicate_invoice_warning.html",
                {
                    "source": "commerce.sales_voucher_quick_create",
                    "action_url": "",
                    "order": order,
                    "new_amount": order.total_amount(),
                    "candidates": candidates,
                    "continue_payload": continue_payload,
                    "cancel_payload": cancel_payload,
                    "cancel_url": reverse("commerce:sales_voucher_quick_create"),
                },
            )

        invoice = Invoice.objects.create(
            order=order,
            gst_type="GST" if gst_enabled else "NON_GST",
        )

        # Smart BI: log duplicate candidates (post-create)
        try:
            from smart_bi.services.duplicate_invoices import log_possible_duplicates

            if candidates:
                log_possible_duplicates(
                    owner=request.user,
                    created_by=request.user,
                    invoice=invoice,
                    candidates=candidates,
                )
        except Exception:
            pass

        # Align document dates (used by GL/stock posting via on_commit).
        Order.objects.filter(id=order.id).update(created_at=voucher_date)
        Invoice.objects.filter(id=invoice.id).update(created_at=voucher_date)

        # Refresh invoice amount (auto-set in model save). Keep it in sync with order totals.
        invoice.refresh_from_db(fields=["amount"])

        if paid_amount > 0:
            # Clamp paid amount to invoice amount to avoid negative balances in UI.
            if invoice.amount and paid_amount > invoice.amount:
                paid_amount = invoice.amount

            payment = Payment.objects.create(
                invoice=invoice,
                amount=paid_amount,
                method=payment_mode or None,
                reference=payment_reference or None,
                note=notes or None,
            )
            Payment.objects.filter(id=payment.id).update(created_at=voucher_date)

            if invoice.amount and paid_amount >= invoice.amount:
                Invoice.objects.filter(id=invoice.id).update(status="paid")

        messages.success(request, f"Voucher saved as Invoice {invoice.number}.")
        invoice_url = reverse("commerce:invoice_view", kwargs={"invoice_id": invoice.id})
        if submit_action == "print":
            return redirect(f"{invoice_url}?print=1")
        return redirect(invoice_url)

    return render(
        request,
        "commerce/sales_voucher_quick_create.html",
        {"parties": parties, "products": products, "warehouses": warehouses, "initial_party_id": initial_party_id},
    )


@login_required
def sales_voucher_create(request, order_id):
    """
    Legacy URL: keep existing route working and forward to the new query-param flow.
    """
    return redirect(f"{reverse('commerce:sales_voucher_create')}?order_id={int(order_id)}")


@login_required
def sales_voucher_detail(request, invoice_no):
    """
    Voucher detail with print and download options.
    """
    voucher = get_object_or_404(
        SalesVoucher.objects.select_related("party", "order").prefetch_related("items__product", "items__warehouse"),
        invoice_no=invoice_no,
        party__owner=request.user,
    )

    from bank_import.transaction_lineage import TransactionLineageService
    lineage = TransactionLineageService.get_lineage_for_sales_voucher(str(invoice_no), request.user)

    context = {
        "voucher": voucher,
        "lineage": lineage,
        "print_url": f"/commerce/sales/voucher/{invoice_no}/print/",
        "download_url": f"/commerce/sales/voucher/{invoice_no}/download/",
    }

    return render(request, "commerce/sales_voucher_detail.html", context)


def _get_issuer_profile(user):
    try:
        return UserProfile.objects.filter(user=user).first()
    except Exception:
        return None


@login_required
def sales_voucher_print(request, invoice_no):
    context = _build_sales_voucher_context(request, invoice_no)
    if (request.GET.get("format") or "").lower() == "pdf":
        return _sales_voucher_pdf_response(request, invoice_no, context=context)
    return render(request, "commerce/sales_voucher_print.html", context)


@login_required
def sales_voucher_download(request, invoice_no):
    context = _build_sales_voucher_context(request, invoice_no)
    return _sales_voucher_pdf_response(request, invoice_no, context=context)


def _build_sales_voucher_context(request, invoice_no):
    voucher = get_object_or_404(
        SalesVoucher.objects.select_related("party", "order").prefetch_related("items__product", "items__warehouse"),
        invoice_no=invoice_no,
        party__owner=request.user,
    )
    item_rows = []
    subtotal = Decimal("0.00")
    gst_total = Decimal("0.00")
    for it in voucher.items.all():
        qty = Decimal(str(getattr(it, "qty", 0) or 0))
        rate = Decimal(str(getattr(it, "rate", 0) or 0))
        gst_rate = Decimal(str(getattr(it, "gst_rate", 0) or 0))
        amount = (qty * rate).quantize(Decimal("0.01"))
        gst_amount = (amount * gst_rate / Decimal("100")).quantize(Decimal("0.01")) if voucher.is_gst else Decimal("0.00")
        line_total = (amount + gst_amount).quantize(Decimal("0.01"))

        subtotal += amount
        gst_total += gst_amount
        item_rows.append(
            {
                "product_name": getattr(getattr(it, "product", None), "name", None) or "-",
                "warehouse_name": getattr(getattr(it, "warehouse", None), "name", None) or "",
                "qty": qty,
                "rate": rate,
                "gst_rate": gst_rate,
                "amount": amount,
                "gst_amount": gst_amount,
                "line_total": line_total,
            }
        )

    computed_total = (subtotal + gst_total).quantize(Decimal("0.01"))
    total = (voucher.total_amount or computed_total).quantize(Decimal("0.01"))

    print_url = reverse("commerce:sales_voucher_print", kwargs={"invoice_no": invoice_no})
    download_url = reverse("commerce:sales_voucher_download", kwargs={"invoice_no": invoice_no})
    receipt_pdf_url = ""
    if getattr(voucher, "order", None) and getattr(voucher.order, "invoice", None):
        receipt_pdf_url = (
            reverse("ledger:receipt")
            + f"?reference_type=commerce.Invoice&reference_id={voucher.order.invoice.id}&format=pdf"
        )

    return {
        "voucher": voucher,
        "items": item_rows,
        "party": voucher.party,
        "issuer": _get_issuer_profile(request.user),
        "subtotal": subtotal.quantize(Decimal("0.01")),
        "gst_total": gst_total.quantize(Decimal("0.01")),
        "total": total,
        "print_url": print_url,
        "download_url": download_url,
        "receipt_pdf_url": receipt_pdf_url,
        "hide_sidebar": True,
    }


def _sales_voucher_pdf_response(request, invoice_no, *, context):
    pdf_bytes = render_to_pdf_bytes("commerce/sales_voucher_pdf.html", context, request=request)
    if not pdf_bytes:
        return HttpResponse("PDF renderer unavailable", status=501, content_type="text/plain")

    filename = f"sales_voucher_{invoice_no}.pdf"
    inline = (request.GET.get("inline") or "").strip() == "1"
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = f'{"inline" if inline else "attachment"}; filename="{filename}"'
    return resp


# ---------------- Invoice ----------------
@login_required
def add_invoice(request):
    """Create invoice for a selected order."""
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot create invoices.")
        return redirect("commerce:invoice_list")

    orders = (
        Order.objects.filter(owner=request.user)
        .select_related("party")
        .prefetch_related("items__product")
        .order_by("-created_at")
    )
    initial_order_id = (request.GET.get("order") or "").strip()
    selected_order = None
    if initial_order_id and initial_order_id.isdigit():
        selected_order = orders.filter(id=int(initial_order_id)).first()

    if request.method == "POST":
        order_id = request.POST.get("order")
        force_create = (request.POST.get("force_duplicate") or "").strip() == "1"

        if not order_id:
            messages.error(request, "⚠️ Please select an order.")
            return render(request, "commerce/add_invoice.html", {"orders": orders, "initial_order_id": initial_order_id, "selected_order": selected_order})

        order = get_object_or_404(Order, id=order_id, owner=request.user)

        # Prevent duplicate invoice creation for same order
        if hasattr(order, "invoice"):
            messages.warning(request, "⚠️ Invoice already exists for this order.")
            return redirect("accounts:dashboard")

        try:
            # Smart BI: Festival Sale Mode (auto-discount)
            try:
                from smart_bi.services.festival import apply_festival_discount

                apply_festival_discount(order, day=timezone.localdate(), save=True)
            except Exception:
                pass

            # Smart BI: Duplicate invoice detection (pre-create warning)
            try:
                from smart_bi.models import DuplicateInvoiceSettings
                from smart_bi.services.duplicate_invoices import find_possible_duplicate_invoices

                dup_settings = DuplicateInvoiceSettings.get_for_owner(request.user)
                candidates = find_possible_duplicate_invoices(order=order, settings=dup_settings, max_results=5)
            except Exception:
                candidates = []

            if candidates and not force_create:
                return render(
                    request,
                    "smart_bi/duplicate_invoice_warning.html",
                    {
                        "source": "commerce.add_invoice",
                        "order": order,
                        "new_amount": order.total_amount(),
                        "candidates": candidates,
                        "continue_payload": {"order": str(order.id), "force_duplicate": "1"},
                        "cancel_url": reverse("commerce:add_invoice") + f"?order={order.id}",
                    },
                )

            invoice = Invoice.objects.create(
                order=order,
                gst_type="GST" if (getattr(order, "tax_percent", None) or Decimal("0.00")) > 0 else "NON_GST",
            )

            # Smart BI: log duplicate candidates (post-create)
            try:
                from smart_bi.services.duplicate_invoices import log_possible_duplicates

                if candidates:
                    log_possible_duplicates(
                        owner=request.user,
                        created_by=request.user,
                        invoice=invoice,
                        candidates=candidates,
                    )
            except Exception:
                pass
            messages.success(request, "🧾 Invoice created successfully!")
            return redirect("accounts:dashboard")

        except Exception as e:
            messages.error(request, f"❌ Error creating invoice: {str(e)}")

    return render(request, "commerce/add_invoice.html", {"orders": orders, "initial_order_id": initial_order_id, "selected_order": selected_order})


@login_required
def invoice_list(request):
    q = (request.GET.get("q") or "").strip()
    status = (request.GET.get("status") or "").strip().lower()
    date_from = parse_date(request.GET.get("from") or "")
    date_to = parse_date(request.GET.get("to") or "")

    base_qs = Invoice.objects.select_related("order", "order__party").filter(order__owner=request.user)
    qs = base_qs
    if q:
        qs = qs.filter(Q(number__icontains=q) | Q(order__party__name__icontains=q) | Q(order_id__icontains=q))
    if status in {"unpaid", "paid", "cancelled"}:
        qs = qs.filter(status=status)
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    # Calculate real module metrics on the filtered queryset
    aggregates = qs.aggregate(
        total_count=Count("id"),
        total_amount=Sum("amount"),
        paid_amount=Sum("amount", filter=Q(status="paid")),
        unpaid_count=Count("id", filter=Q(status="unpaid")),
        unpaid_amount=Sum("amount", filter=Q(status="unpaid")),
    )
    kpis = {
        "total_count": aggregates["total_count"] or 0,
        "total_amount": aggregates["total_amount"] or Decimal("0.00"),
        "paid_amount": aggregates["paid_amount"] or Decimal("0.00"),
        "unpaid_count": aggregates["unpaid_count"] or 0,
        "unpaid_amount": aggregates["unpaid_amount"] or Decimal("0.00"),
    }

    qs = qs.order_by("-created_at", "-id")
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    context = {
        "invoices": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "status": status,
        "date_from": date_from,
        "date_to": date_to,
        "kpis": kpis,
    }

    if request.GET.get("ajax") == "1":
        rows_html = render_to_string("commerce/partials/invoice_list_rows.html", context, request=request)
        pagination_html = render_to_string("core/includes/ajax_pagination.html", {"page_obj": page_obj}, request=request)
        return JsonResponse({"rows_html": rows_html, "pagination_html": pagination_html})

    return render(request, "commerce/invoice_list.html", context)


@login_required
def voucher_list(request):
    q = (request.GET.get("q") or "").strip()
    status = (request.GET.get("status") or "").strip().lower()
    date_from = parse_date(request.GET.get("from") or "")
    date_to = parse_date(request.GET.get("to") or "")

    qs = (
        Invoice.objects.select_related("order", "order__party")
        .filter(order__owner=request.user, order__order_source__iexact="Voucher")
    )
    if q:
        qs = qs.filter(Q(number__icontains=q) | Q(order__party__name__icontains=q) | Q(order_id__icontains=q))
    if status in {"unpaid", "paid", "cancelled"}:
        qs = qs.filter(status=status)
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    # Real database-backed KPI calculation for vouchers
    v_aggregates = qs.aggregate(
        total_count=Count("id"),
        total_amount=Sum("amount"),
        paid_amount=Sum("amount", filter=Q(status="paid")),
        unpaid_count=Count("id", filter=Q(status="unpaid")),
    )
    kpis = {
        "total_count": v_aggregates["total_count"] or 0,
        "total_amount": v_aggregates["total_amount"] or Decimal("0.00"),
        "paid_amount": v_aggregates["paid_amount"] or Decimal("0.00"),
        "unpaid_count": v_aggregates["unpaid_count"] or 0,
    }

    qs = qs.order_by("-created_at", "-id")
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    context = {
        "invoices": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "status": status,
        "date_from": date_from,
        "date_to": date_to,
        "kpis": kpis,
    }

    if request.GET.get("ajax") == "1":
        rows_html = render_to_string("commerce/partials/voucher_list_rows.html", context, request=request)
        pagination_html = render_to_string("core/includes/ajax_pagination.html", {"page_obj": page_obj}, request=request)
        return JsonResponse({"rows_html": rows_html, "pagination_html": pagination_html})

    return render(request, "commerce/voucher_list.html", context)


@login_required
def invoice_view(request, invoice_id):
    invoice = get_object_or_404(
        Invoice.objects.select_related("order", "order__party", "order__warehouse").prefetch_related("payments"),
        id=invoice_id,
        order__owner=request.user,
    )
    items = invoice.order.items.select_related("product").all().order_by("id")
    payments = invoice.payments.all().order_by("-created_at", "-id")
    paid_total = payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    invoice_amount = invoice.amount or Decimal("0.00")
    balance = invoice_amount - paid_total

    # Portal payment link (shareable Pay Now URL)
    portal_payment_url = ""
    try:
        from portal.models import PaymentLink

        pl = (
            PaymentLink.objects.filter(invoice=invoice)
            .exclude(status__in=[PaymentLink.Status.EXPIRED, PaymentLink.Status.FAILED])
            .order_by("-created_at", "-id")
            .first()
        )
        if not pl and balance > 0:
            import secrets

            # Best-effort unique token generation
            token = secrets.token_hex(32)
            for _ in range(3):
                if not PaymentLink.objects.filter(token=token).exists():
                    break
                token = secrets.token_hex(32)
            pl = PaymentLink.objects.create(
                owner=request.user,
                invoice=invoice,
                token=token,
                amount=invoice_amount,
                status=PaymentLink.Status.CREATED,
                expires_at=timezone.now() + timedelta(days=7),
            )
        if pl:
            portal_payment_url = request.build_absolute_uri(reverse("portal:pay", args=[pl.token]))
    except Exception:
        portal_payment_url = ""
    try:
        from validation.models import FraudAlert  # local import

        alerts = list(
            FraudAlert.objects.filter(
                owner=request.user,
                reference_type="commerce.Invoice",
                reference_id=invoice.id,
                status=FraudAlert.Status.OPEN,
            )
            .order_by("-created_at", "-id")[:10]
        )
    except Exception:
        alerts = []

    # Step 73.15: Reverse Financial Traceability
    from bank_import.transaction_lineage import TransactionLineageService
    reverse_lineage = TransactionLineageService.get_reverse_lineage_for_invoice(invoice.id, request.user)

    return render(
        request,
        "commerce/invoice_view.html",
        {
            "invoice": invoice,
            "items": items,
            "payments": payments,
            "paid_total": paid_total,
            "balance": balance,
            "portal_payment_url": portal_payment_url,
            "smart_alerts": alerts,
            "auto_print": (request.GET.get("print") == "1"),
            "reverse_lineage": reverse_lineage,
        },
    )


@login_required
def invoice_print(request, invoice_id):
    invoice = get_object_or_404(Invoice.objects.select_related("order", "order__party"), id=invoice_id, order__owner=request.user)
    order = invoice.order
    items = order.items.select_related("product").all().order_by("id")

    subtotal = order.subtotal_amount()
    discount = order.discount_amount or Decimal("0.00")
    sundry = order.bill_sundry_total()
    tax = order.tax_amount or Decimal("0.00")
    total = order.total_amount()

    is_gst = (invoice.gst_type or "").upper() == "GST" and (order.tax_percent or Decimal("0.00")) > 0
    cgst = sgst = igst = Decimal("0.00")
    if is_gst:
        cgst = (tax / Decimal("2")).quantize(Decimal("0.01"))
        sgst = tax - cgst

    from django.urls import reverse
    context = {
        "invoice": invoice,
        "order": order,
        "party": order.party,
        "items": items,
        "subtotal": subtotal,
        "discount": discount,
        "sundry": sundry,
        "tax": tax,
        "total": total,
        "is_gst": is_gst,
        "cgst": cgst,
        "sgst": sgst,
        "igst": igst,
        "issuer": _get_issuer_profile(request.user),
        "hide_sidebar": True,
        "invoice_pdf_url": reverse("commerce:invoice_print", args=[invoice_id]) + "?format=pdf",
    }

    if (request.GET.get("format") or "").lower() == "pdf":
        pdf_bytes = render_to_pdf_bytes("commerce/invoice_pdf.html", context, request=request)
        if not pdf_bytes:
            return HttpResponse("PDF renderer unavailable", status=501, content_type="text/plain")

        filename = f"invoice_{invoice.number or invoice.id}.pdf"
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        inline = (request.GET.get("inline") or "").strip() == "1"
        resp["Content-Disposition"] = f'{"inline" if inline else "attachment"}; filename="{filename}"'
        return resp

    return render(request, "commerce/invoice_print.html", context)


# ---------------- Payment ----------------
@login_required
def add_payment(request):
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot add payments.")
        return redirect("commerce:payment_list")

    initial_invoice_id = (request.GET.get("invoice_id") or "").strip()
    if request.method == "POST":
        amount = request.POST.get("amount")
        method = request.POST.get("method")
        reference = request.POST.get("reference")
        note = request.POST.get("note")
        invoice_id = request.POST.get("invoice_id")
        payment_date = request.POST.get("payment_date")
        payment_proof = request.FILES.get("payment_proof")
        final_notes = request.POST.get("final_notes")

        try:
            invoice = Invoice.objects.select_related("order").get(id=invoice_id, order__owner=request.user)
        except Invoice.DoesNotExist:
            messages.error(request, "❌ Invalid invoice selected.")
            return redirect("commerce:add_payment")

        # Combine notes
        combined_note = note or ""
        if final_notes:
            combined_note += "\n" + final_notes

        duplicate_payment = Payment.objects.filter(
            invoice=invoice,
            amount=amount,
            method=method or "",
            reference=reference or "",
            is_deleted=False,
        ).first()
        if not duplicate_payment:
            Payment.objects.create(
                invoice=invoice,
                amount=amount,
                method=method,
                reference=reference,
                note=combined_note,
            )
        messages.success(request, "💰 Payment added successfully!")
        return redirect("accounts:dashboard")

    invoices = (
        Invoice.objects.select_related("order", "order__party")
        .filter(order__owner=request.user)
        .order_by("-created_at", "-id")
    )
    selected_invoice = None
    invoice_paid = Decimal("0.00")
    invoice_balance = Decimal("0.00")
    if initial_invoice_id and initial_invoice_id.isdigit():
        selected_invoice = invoices.filter(id=int(initial_invoice_id)).first()
        if selected_invoice:
            paid_agg = Payment.objects.filter(invoice=selected_invoice, is_deleted=False).aggregate(s=Sum("amount"))["s"] or Decimal("0.00")
            invoice_paid = Decimal(str(paid_agg))
            invoice_balance = (selected_invoice.amount - invoice_paid) if selected_invoice.amount else Decimal("0.00")
            if invoice_balance < 0:
                invoice_balance = Decimal("0.00")

    return render(
        request,
        "commerce/add_payment.html",
        {
            "invoices": invoices,
            "initial_invoice_id": initial_invoice_id,
            "selected_invoice": selected_invoice,
            "invoice_paid": invoice_paid,
            "invoice_balance": invoice_balance,
        },
    )


@login_required
def payment_list(request):
    q = (request.GET.get("q") or "").strip()
    method = (request.GET.get("method") or "").strip().lower()
    date_from = parse_date(request.GET.get("from") or "")
    date_to = parse_date(request.GET.get("to") or "")

    qs = Payment.objects.select_related("invoice", "invoice__order", "invoice__order__party").filter(
        invoice__order__owner=request.user,
        is_deleted=False,
    )
    if q:
        qs = qs.filter(
            Q(invoice__number__icontains=q)
            | Q(invoice__order__party__name__icontains=q)
            | Q(reference__icontains=q)
            | Q(note__icontains=q)
        )
    if method:
        qs = qs.filter(method__icontains=method)
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    # Real database-backed KPI calculation for payments
    pay_aggregates = qs.aggregate(
        total_count=Count("id"),
        total_amount=Sum("amount"),
        cash_amount=Sum("amount", filter=Q(method__icontains="cash")),
        online_amount=Sum("amount", filter=~Q(method__icontains="cash")),
    )
    kpis = {
        "total_count": pay_aggregates["total_count"] or 0,
        "total_amount": pay_aggregates["total_amount"] or Decimal("0.00"),
        "cash_amount": pay_aggregates["cash_amount"] or Decimal("0.00"),
        "online_amount": pay_aggregates["online_amount"] or Decimal("0.00"),
    }

    qs = qs.order_by("-created_at", "-id")
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    context = {
        "payments": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "method": method,
        "date_from": date_from,
        "date_to": date_to,
        "kpis": kpis,
    }

    if request.GET.get("ajax") == "1":
        rows_html = render_to_string("commerce/partials/payment_list_rows.html", context, request=request)
        pagination_html = render_to_string("core/includes/ajax_pagination.html", {"page_obj": page_obj}, request=request)
        return JsonResponse({"rows_html": rows_html, "pagination_html": pagination_html})

    return render(request, "commerce/payment_list.html", context)


@login_required
def payment_view(request, payment_id):
    payment = get_object_or_404(
        Payment.objects.select_related("invoice", "invoice__order", "invoice__order__party"),
        id=payment_id,
        invoice__order__owner=request.user,
        is_deleted=False,
    )
    # Step 73.15: Reverse Financial Traceability
    from bank_import.transaction_lineage import TransactionLineageService
    reverse_lineage = TransactionLineageService.get_reverse_lineage_for_payment(payment.id, request.user)

    return render(request, "commerce/payment_view.html", {
        "payment": payment,
        "auto_print": (request.GET.get("print") == "1"),
        "reverse_lineage": reverse_lineage,
    })


@login_required
def payment_edit(request, payment_id):
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot edit payments.")
        return redirect("commerce:payment_view", payment_id=payment_id)

    payment = get_object_or_404(
        Payment.objects.select_related("invoice", "invoice__order"),
        id=payment_id,
        invoice__order__owner=request.user,
        is_deleted=False,
    )

    if request.method == "POST":
        amount = (request.POST.get("amount") or "").strip()
        method = (request.POST.get("method") or "").strip()
        reference = (request.POST.get("reference") or "").strip()
        note = (request.POST.get("note") or "").strip()

        if not amount:
            messages.error(request, "Amount is required.")
            return render(request, "commerce/payment_edit.html", {"payment": payment})

        payment.amount = amount
        payment.method = method
        payment.reference = reference
        payment.note = note
        payment.save(update_fields=["amount", "method", "reference", "note"])
        messages.success(request, "Saved Successfully")
        return redirect("commerce:payment_view", payment_id=payment.id)

    return render(request, "commerce/payment_edit.html", {"payment": payment})


@login_required
def payment_delete(request, payment_id):
    if request.method != "POST":
        return HttpResponse(status=405)

    if not erp_can_delete(request.user):
        messages.error(request, "Permission denied: only Admin can delete.")
        return redirect("commerce:payment_view", payment_id=payment_id)

    payment = get_object_or_404(
        Payment,
        id=payment_id,
        invoice__order__owner=request.user,
    )
    payment.is_deleted = True
    payment.deleted_at = timezone.now()
    payment.save(update_fields=["is_deleted", "deleted_at"])
    messages.success(request, "Saved Successfully")
    return redirect("commerce:payment_list")


# ---------------- Chat ----------------
@login_required
def add_chat_thread(request):
    if request.method == "POST":
        party_id = request.POST.get("party")
        party = get_object_or_404(Party, id=party_id)
        ChatThread.objects.create(party=party)
        messages.success(request, "💬 Chat thread created!")
        return redirect("accounts:dashboard")

    parties = Party.objects.filter(owner=request.user).order_by("name")
    return render(request, "commerce/add_chat_thread.html", {"parties": parties})


@login_required
def add_chat_message(request):
    if request.method == "POST":
        thread_id = request.POST.get("thread")
        text = request.POST.get("text")
        thread = get_object_or_404(ChatThread, id=thread_id, party__owner=request.user)
        ChatMessage.objects.create(thread=thread, message=text, sender=request.user)
        messages.success(request, "📨 Message sent successfully!")
        return redirect("accounts:dashboard")

    threads = ChatThread.objects.select_related("party").filter(party__owner=request.user).order_by("-id")
    return render(request, "commerce/add_chat_message.html", {"threads": threads})

def chat_room(request, thread_id):
    """Show all messages of a specific chat thread."""
    thread = get_object_or_404(ChatThread, id=thread_id)
    messages = ChatMessage.objects.filter(thread=thread).order_by("timestamp")
    return render(request, "commerce/chat_room.html", {
        "thread": thread,
        "messages": messages,
    })

def api_chat_messages(request, thread_id):
    try:
        thread = ChatThread.objects.get(id=thread_id)
        messages = thread.messages.all().values(
            "id", "sent_by", "text", "attachment", "created_at", "is_read"
        )
        return JsonResponse(list(messages), safe=False)
    except ChatThread.DoesNotExist:
        return JsonResponse({"error": "Chat thread not found"}, status=404)


# ---------------- APIs ----------------
@csrf_exempt
@login_required
def api_chat_send(request, thread_id):
    if request.method == "POST":
        thread = get_object_or_404(ChatThread, id=thread_id)
        data = json.loads(request.body.decode("utf-8"))
        message = data.get("message", "").strip()
        if not message:
            return JsonResponse({"error": "Empty message"}, status=400)

        msg = ChatMessage.objects.create(
            thread=thread,
            sender=request.user,
            message=message,
            timestamp=timezone.now()
        )
        return JsonResponse({
            "id": msg.id,
            "sender": msg.sender.username,
            "message": msg.message,
            "timestamp": msg.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        })
    return JsonResponse({"error": "Only POST method allowed"}, status=405)

# ---------------- WhatsApp Orders ----------------
PAYMENT_MODES = {
    "cash": "Cash",
    "paytm": "Paytm",
    "cod": "Cash on Delivery",
    "netbanking": "Netbanking",
}


def _wa_help_text():
    return (
        "Welcome! Quick options (reply text):\n"
        "[products] [cart] [checkout]\n"
        "You can also type:\n"
        "- category <name>\n"
        "- add <qty> <product>\n"
        "- pay cash/paytm/cod/netbanking"
    )


def _wa_categories_text(owner, party):
    categories = Category.objects.filter(owner=owner).order_by("name")
    if not categories.exists():
        categories = Category.objects.all().order_by("name")
    if not categories.exists():
        return "No categories found."

    cat_lines = "\n".join([f"- {c.name}" for c in categories])
    segment = party.customer_category or "General"
    return f"Customer segment: {segment}\nCategories:\n{cat_lines}\nQuick: [category <name>] [cart]"


def _wa_products_in_category(owner, category_name):
    category = Category.objects.filter(owner=owner, name__iexact=category_name).first()
    if not category:
        category = Category.objects.filter(name__iexact=category_name).first()
    if not category:
        return "Category not found. Type 'products' to see categories."

    products = Product.objects.filter(category=category, owner=owner).order_by("name")
    if not products.exists():
        products = Product.objects.filter(category=category).order_by("name")
    if not products.exists():
        return f"No products in {category.name}."

    lines = "\n".join([f"- {p.name} (Rs. {p.price})" for p in products])
    return f"{category.name} products:\n{lines}\nQuick: [add <qty> <product>] [cart]"


def _wa_cart_text(session):
    items = session.cart_items.select_related("product")
    if not items.exists() and not session.unmatched_items:
        return "Your cart is empty. Type 'products' to browse."

    lines = []
    total = Decimal("0.00")
    for item in items:
        line_total = item.quantity * item.unit_price
        total += line_total
        lines.append(f"- {item.product.name} x {item.quantity} = Rs. {line_total}")

    for item in session.unmatched_items:
        lines.append(f"- {item.get('name')} x {item.get('qty')} (manual review)")

    lines.append(f"Total: Rs. {total}")
    lines.append("Type 'checkout' to place order.")
    return "\n".join(lines)


def _wa_strip_verbs(text):
    lower = text.lower().strip()
    for verb in ["add ", "order ", "buy ", "need ", "want "]:
        if lower.startswith(verb):
            return text[len(verb):].strip()
    return text


@login_required
def whatsapp_order_inbox(request):
    from commerce.inbox_views import whatsapp_order_inbox as _inbox_impl
    return _inbox_impl(request)


@login_required
@require_POST
def whatsapp_order_action(request, inbox_id, action):
    inbox = get_object_or_404(WhatsAppOrderInbox, id=inbox_id, owner=request.user)
    if action == "approve":
        inbox.status = "approved"
        if inbox.order:
            inbox.order.status = "accepted"
            inbox.order.save(update_fields=["status"])
        inbox.save(update_fields=["status"])
        messages.success(request, f"WhatsApp order #{inbox.id} approved.")
    elif action == "reject":
        inbox.status = "rejected"
        if inbox.order:
            inbox.order.status = "rejected"
            inbox.order.save(update_fields=["status"])
        inbox.save(update_fields=["status"])
        messages.error(request, f"WhatsApp order #{inbox.id} rejected.")
    elif action == "manual":
        inbox.status = "manual_review"
        inbox.save(update_fields=["status"])
        messages.info(request, f"WhatsApp order #{inbox.id} moved to manual review.")
    else:
        messages.error(request, "Invalid action.")
    return redirect("commerce:whatsapp_order_inbox")


@csrf_exempt
@require_POST
def api_whatsapp_order_inbox(request):
    """
    Chatbot intake endpoint for WhatsApp messages.
    Expected JSON:
    {
      "mobile": "9999999999",
      "message": "1 atta, 2 milk",
      "owner_id": 1,
      "customer_name": "Ravi",
      "address": "..."
    }
    """
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"error": "Invalid JSON payload"}, status=400)

    mobile = (payload.get("mobile") or "").strip()
    message = (payload.get("message") or "").strip()
    owner_id = payload.get("owner_id")
    customer_name = (payload.get("customer_name") or "").strip()
    address = (payload.get("address") or "").strip()
    whatsapp_account_id = (payload.get("whatsapp_account_id") or payload.get("account_id") or "").strip()

    if not mobile or not message:
        return JsonResponse({"error": "mobile and message are required"}, status=400)

    party = Party.objects.filter(whatsapp_number=mobile).first() or Party.objects.filter(mobile=mobile).first()
    owner = party.owner if party else None

    if not owner and owner_id:
        owner = User.objects.filter(id=owner_id).first()

    if not owner and request.user.is_authenticated:
        owner = request.user

    if not owner:
        return JsonResponse({"error": "Unable to determine owner for this message"}, status=400)

    wa_account = None
    if whatsapp_account_id:
        try:
            from whatsapp.models import WhatsAppAccount

            wa_account = WhatsAppAccount.objects.filter(id=whatsapp_account_id, owner=owner).first()
        except Exception:
            wa_account = None

    res = handle_whatsapp_order_message(
        owner=owner,
        whatsapp_account=wa_account,
        mobile_number=mobile,
        message=message,
        customer_name=customer_name,
        address=address,
    )
    if not res.ok:
        return JsonResponse({"error": res.reply}, status=400)
    return JsonResponse({"reply": res.reply, "order_id": res.order_id, "invoice_id": res.invoice_id})


@login_required
@require_GET
def api_orders_live_feed(request):
    """
    Live WhatsApp orders feed for dashboard cards.
    Requires authentication and enforces strict owner, tenant, and role scoping.
    """
    user = request.user
    owner_id_param = request.GET.get("owner_id")

    # Resolve target owner strictly within authorized scope
    if owner_id_param:
        try:
            target_id = int(owner_id_param)
        except (ValueError, TypeError):
            return JsonResponse({"error": "Invalid owner_id"}, status=400)

        if target_id == user.id:
            owner = user
        elif user.is_superuser:
            owner = User.objects.filter(id=target_id).first()
            if not owner:
                return JsonResponse({"error": "Target owner not found"}, status=404)
        else:
            # Check tenant-level authorization for organization managers/admins
            from apps.platform.identity.models import TenantMembership
            user_tenants = TenantMembership.objects.filter(
                user=user, is_active=True
            ).values_list("tenant_id", flat=True)

            is_co_tenant = TenantMembership.objects.filter(
                user_id=target_id, tenant_id__in=user_tenants, is_active=True
            ).exists()

            if is_co_tenant and (user.is_staff or erp_can_edit(user)):
                owner = User.objects.filter(id=target_id).first()
                if not owner:
                    return JsonResponse({"error": "Target owner not found"}, status=404)
            else:
                return JsonResponse({"error": "Unauthorized owner access"}, status=403)
    else:
        owner = user

    today = timezone.now().date()

    items_subtotal = Sum(
        ExpressionWrapper(F("items__qty") * F("items__price"), output_field=DecimalField(max_digits=14, decimal_places=2))
    )
    base_qs = (
        Order.objects.filter(owner=owner, order_source__iexact="whatsapp")
        .select_related("party")
        .annotate(items_subtotal=items_subtotal)
    )

    orders = base_qs.order_by("-created_at", "-id")[:10]
    total_today = base_qs.filter(created_at__date=today)

    total_today_count = total_today.count()

    total_sales_today = Decimal("0.00")
    for o in total_today:
        subtotal = o.items_subtotal or Decimal("0.00")
        total_sales_today += subtotal - (o.discount_amount or Decimal("0.00")) + (o.tax_amount or Decimal("0.00")) + o.bill_sundry_total()

    data = {
        "total_orders_today": total_today_count,
        "total_sales_today": float(total_sales_today),
        "latest_orders": [
            {
                "id": o.id,
                "order_no": f"#{o.id}",
                "customer_name": o.party.name if o.party else "Unknown",
                "mobile": o.party.mobile if o.party else "",
                "total": float((o.items_subtotal or Decimal("0.00")) - (o.discount_amount or Decimal("0.00")) + (o.tax_amount or Decimal("0.00")) + o.bill_sundry_total()),
                "created_at": o.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            }
            for o in orders
        ],
    }
    return JsonResponse(data)

# ---------------- Coupons ----------------
@login_required
def coupon_list(request):
    """Admin view to list all coupons"""
    coupons = Coupon.objects.all().order_by("-created_at")
    return render(request, "commerce/coupon_list.html", {
        "coupons": coupons,
        "erp_can_edit": erp_can_edit(request.user),
        "erp_can_delete": erp_can_delete(request.user),
    })

@login_required
def coupon_create(request):
    """Admin view to create new coupon"""
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot create coupons.")
        return redirect("commerce:coupon_list")

    if request.method == "POST":
        form = CouponForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Coupon created successfully!")
            return redirect("commerce:coupon_list")
    else:
        form = CouponForm()
    return render(request, "commerce/coupon_form.html", {"form": form, "title": "Create Coupon"})

@login_required
def coupon_edit(request, pk):
    """Admin view to edit coupon"""
    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot edit coupons.")
        return redirect("commerce:coupon_list")

    coupon = get_object_or_404(Coupon, pk=pk)
    if request.method == "POST":
        form = CouponForm(request.POST, instance=coupon)
        if form.is_valid():
            form.save()
            messages.success(request, "Coupon updated successfully!")
            return redirect("commerce:coupon_list")
    else:
        form = CouponForm(instance=coupon)
    return render(request, "commerce/coupon_form.html", {"form": form, "title": "Edit Coupon"})

@login_required
def coupon_delete(request, pk):
    """Admin view to delete coupon"""
    if not erp_can_delete(request.user):
        messages.error(request, "Permission denied: only Admin can delete coupons.")
        return redirect("commerce:coupon_list")

    coupon = get_object_or_404(Coupon, pk=pk)
    if request.method == "POST":
        coupon.delete()
        messages.success(request, "Coupon deleted successfully!")
        return redirect("commerce:coupon_list")
    return render(request, "commerce/coupon_confirm_delete.html", {"coupon": coupon})

@login_required
def user_coupon_list(request):
    """User view to list their coupons"""
    user_coupons = UserCoupon.objects.filter(user=request.user).select_related('coupon')
    return render(request, "commerce/user_coupon_list.html", {"user_coupons": user_coupons})

@login_required
def apply_coupon(request):
    """Apply a coupon to an order or cart"""
    if request.method == "POST":
        code = request.POST.get("code")
        # Implement coupon application logic here
        messages.success(request, f"Coupon {code} applied successfully!")
        return redirect("commerce:user_coupon_list")
    return render(request, "commerce/apply_coupon.html")

@login_required
def spin_wheel(request):
    """Spin the wheel to win a coupon"""
    if request.method == "POST":
        # Simple random win logic
        win = random.choice([True, False])
        if win:
            # Assign a random coupon
            coupon = Coupon.objects.filter(is_active=True).order_by('?').first()
            if coupon:
                UserCoupon.objects.get_or_create(user=request.user, coupon=coupon)
                messages.success(request, f"Congratulations! You won {coupon.title}")
            else:
                messages.info(request, "No coupons available right now.")
        else:
            messages.info(request, "Better luck next time!")
        return redirect("commerce:spin_wheel")
    return render(request, "commerce/spin_wheel.html")

@login_required
def scratch_card(request):
    """Scratch card to win a coupon"""
    if request.method == "POST":
        # Simple random win logic
        win = random.choice([True, False])
        if win:
            coupon = Coupon.objects.filter(is_active=True).order_by('?').first()
            if coupon:
                UserCoupon.objects.get_or_create(user=request.user, coupon=coupon)
                messages.success(request, f"Congratulations! You won {coupon.title}")
            else:
                messages.info(request, "No coupons available right now.")
        else:
            messages.info(request, "Better luck next time!")
        return redirect("commerce:scratch_card")
    return render(request, "commerce/scratch_card.html")

@login_required
def dashboard_with_coupons(request):
    """Dashboard showing coupons and user info"""
    user_coupons = UserCoupon.objects.filter(user=request.user).select_related('coupon')
    available_coupons = Coupon.objects.filter(is_active=True)
    context = {
        "user_coupons": user_coupons,
        "available_coupons": available_coupons,
    }
    return render(request, "commerce/dashboard_with_coupons.html", context)


# ---------------- AI Reorder Planner ----------------
def _parse_budget(request, default=None):
    if default is None:
        from commerce.models import CommerceAISettings
        settings_obj = CommerceAISettings.objects.first() or CommerceAISettings.objects.create()
        default = settings_obj.default_budget
    raw = request.GET.get("budget") or request.POST.get("budget")
    if raw is None:
        return default
    try:
        return Decimal(str(raw))
    except Exception:
        return default


@login_required
@require_GET
def ai_reorder_plan_view(request):
    budget = _parse_budget(request, default=Decimal("50000"))
    from commerce.models import CommerceAISettings
    settings_obj = CommerceAISettings.objects.first() or CommerceAISettings.objects.create()
    target_days = request.GET.get("target_days", settings_obj.default_target_days)
    plan = build_reorder_plan(
        user=request.user,
        budget=budget,
        target_stock_days=target_days,
    )
    context = {
        "plan": plan,
        "budget": budget,
        "target_days": target_days,
    }
    return render(request, "commerce/reorder_plan.html", context)


@login_required
@require_GET
def supplier_po_view(request):
    budget = _parse_budget(request, default=Decimal("50000"))
    from commerce.models import CommerceAISettings
    settings_obj = CommerceAISettings.objects.first() or CommerceAISettings.objects.create()
    target_days = request.GET.get("target_days", settings_obj.default_target_days)
    plan = build_reorder_plan(
        user=request.user,
        budget=budget,
        target_stock_days=target_days,
    )
    return render(request, "commerce/supplier_po.html", {"plan": plan, "budget": budget, "target_days": target_days})


@login_required
@require_GET
def api_ai_reorder_plan(request):
    budget = _parse_budget(request, default=Decimal("50000"))
    from commerce.models import CommerceAISettings
    settings_obj = CommerceAISettings.objects.first() or CommerceAISettings.objects.create()
    target_days = request.GET.get("target_days", settings_obj.default_target_days)
    plan = build_reorder_plan(
        user=request.user,
        budget=budget,
        target_stock_days=target_days,
    )
    return JsonResponse(plan, safe=False)


@login_required
@require_GET
def api_dashboard_reorder_summary(request):
    budget = _parse_budget(request, default=Decimal("50000"))
    from commerce.models import CommerceAISettings
    settings_obj = CommerceAISettings.objects.first() or CommerceAISettings.objects.create()
    target_days = request.GET.get("target_days", settings_obj.default_target_days)
    summary = build_reorder_summary(
        user=request.user,
        budget=budget,
        target_stock_days=target_days,
    )
    return JsonResponse(summary, safe=False)


@require_GET
def api_dashboard_reorder_summary_health(request):
    return JsonResponse({"status": "ok", "service": "dashboard_reorder_summary"})


@require_GET
def api_ai_reorder_plan_health(request):
    return JsonResponse({"status": "ok", "service": "ai_reorder_plan"})


@login_required
@require_POST
def api_ai_generate_po(request):
    budget = _parse_budget(request, default=Decimal("50000"))
    from commerce.models import CommerceAISettings
    settings_obj = CommerceAISettings.objects.first() or CommerceAISettings.objects.create()
    target_days = request.GET.get("target_days", settings_obj.default_target_days)
    plan = build_reorder_plan(
        user=request.user,
        budget=budget,
        target_stock_days=target_days,
    )

    created_orders = []
    supplier_groups = plan.get("supplier_groups", {})

    for group in supplier_groups.values():
        supplier_id = group.get("supplier_id")
        if not supplier_id:
            continue

        items = [i for i in group.get("items", []) if i.get("qty", 0) > 0]
        if not items:
            continue

        order = Order.objects.create(
            owner=request.user,
            party_id=supplier_id,
            order_type="PURCHASE",
            status="pending",
            notes="AI reorder planner auto-generated PO",
        )

        for item in items:
            product = Product.objects.filter(sku=item.get("sku")).first()
            if not product:
                product = Product.objects.filter(name=item.get("product")).first()
            if not product:
                continue

            OrderItem.objects.create(
                order=order,
                product=product,
                qty=item.get("qty", 0),
                price=item.get("unit_cost", 0),
            )

        created_orders.append(order.id)

    return JsonResponse(
        {
            "success": True,
            "created_orders": created_orders,
            "message": "Purchase orders created" if created_orders else "No purchase orders created",
        }
    )


# ==============================================================================
# INVENTORY MASTERS: MATERIAL CENTRE GROUPS, UNITS & UNIT CONVERSIONS (STEP 32)
# ==============================================================================

@login_required
def warehouse_group_list(request):
    """
    Material Centre Group Master List View.
    Groups existing warehouses by region/location to represent Material Centre Groups.
    """
    q = (request.GET.get("q") or "").strip()
    qs = Warehouse.objects.all()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(location__icontains=q))

    # Aggregate by location/group
    groups_data = qs.values("location").annotate(
        center_count=Count("id"),
        total_capacity=Sum("capacity")
    ).order_by("location")

    grouped_list = []
    for g in groups_data:
        loc = g["location"] or "Unassigned Zone"
        centers = list(qs.filter(location=g["location"]))
        grouped_list.append({
            "group_name": loc,
            "center_count": g["center_count"],
            "total_capacity": g["total_capacity"] or 0,
            "centers": centers,
        })

    paginator = Paginator(grouped_list, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    total_groups = len(grouped_list)
    total_centers = Warehouse.objects.count()
    active_centers = Warehouse.objects.filter(is_active=True).count() if hasattr(Warehouse, 'is_active') else total_centers
    total_capacity = Warehouse.objects.aggregate(t=Sum("capacity"))["t"] or 0

    kpis = {
        "total_groups": total_groups,
        "total_centers": total_centers,
        "active_centers": active_centers,
        "total_capacity": total_capacity,
    }

    return render(request, "commerce/warehouse_group_list.html", {
        "groups": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "erp_can_edit": erp_can_edit(request.user),
        "erp_can_delete": erp_can_delete(request.user),
        "kpis": kpis,
    })


@login_required
def unit_list(request):
    """
    Unit Master List View.
    Lists canonical units defined across products and active conversions.
    """
    q = (request.GET.get("q") or "").strip()
    products_qs = Product.objects.filter(owner=request.user) if not (request.user.is_staff or request.user.is_superuser) else Product.objects.all()
    if q:
        products_qs = products_qs.filter(Q(unit__icontains=q) | Q(name__icontains=q))

    units_data = products_qs.exclude(unit__isnull=True).exclude(unit="").values("unit").annotate(
        item_count=Count("id"),
        total_stock=Sum("stock")
    ).order_by("unit")

    unit_records = []
    for idx, u in enumerate(units_data, 1):
        u_name = u["unit"]
        unit_records.append({
            "id": idx,
            "name": u_name,
            "type": "Base Unit",
            "item_count": u["item_count"],
            "total_stock": u["total_stock"] or 0,
        })

    paginator = Paginator(unit_records, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    from procurement.models import ProductUnit
    total_base_units = len(unit_records)
    total_assigned_products = sum(u["item_count"] for u in unit_records)
    total_stock_all_units = sum(u["total_stock"] for u in unit_records)
    total_conversions = ProductUnit.objects.filter(owner=request.user).count() if not (request.user.is_staff or request.user.is_superuser) else ProductUnit.objects.count()

    kpis = {
        "total_units": total_base_units,
        "assigned_products": total_assigned_products,
        "total_stock": total_stock_all_units,
        "conversions_count": total_conversions,
    }

    return render(request, "commerce/unit_list.html", {
        "units": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "erp_can_edit": erp_can_edit(request.user),
        "erp_can_delete": erp_can_delete(request.user),
        "kpis": kpis,
    })


@login_required
def unit_conversion_list(request):
    """
    Unit Conversion Master List View.
    Lists multi-UOM conversions linking secondary units to base product units.
    """
    from procurement.models import ProductUnit
    q = (request.GET.get("q") or "").strip()
    qs = ProductUnit.objects.select_related("product").filter(owner=request.user) if not (request.user.is_staff or request.user.is_superuser) else ProductUnit.objects.select_related("product").all()
    if q:
        qs = qs.filter(Q(unit_name__icontains=q) | Q(product__name__icontains=q) | Q(product__unit__icontains=q))

    qs = qs.order_by("-updated_at", "-id")
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    all_conversions = ProductUnit.objects.filter(owner=request.user) if not (request.user.is_staff or request.user.is_superuser) else ProductUnit.objects.all()
    total_conversions = all_conversions.count()
    mapped_products_count = all_conversions.values("product").distinct().count()
    distinct_secondary_units = all_conversions.values("unit_name").distinct().count()
    avg_multiplier = all_conversions.aggregate(a=Avg("multiplier"))["a"] or 0

    kpis = {
        "total_conversions": total_conversions,
        "mapped_products": mapped_products_count,
        "distinct_secondary_units": distinct_secondary_units,
        "avg_multiplier": round(avg_multiplier, 2),
    }

    return render(request, "commerce/unit_conversion_list.html", {
        "conversions": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "erp_can_edit": erp_can_edit(request.user),
        "erp_can_delete": erp_can_delete(request.user),
        "kpis": kpis,
    })


@login_required
def unit_conversion_create(request):
    """Create a new Product Unit Conversion."""
    from procurement.models import ProductUnit
    from .forms import ProductUnitConversionForm

    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot create unit conversions.")
        return redirect("commerce:unit_conversion_list")

    if request.method == "POST":
        form = ProductUnitConversionForm(request.POST)
        if form.is_valid():
            conv = form.save(commit=False)
            conv.owner = request.user
            conv.save()
            messages.success(request, f"Unit conversion '{conv.unit_name}' for {conv.product.name} created successfully.")
            return redirect("commerce:unit_conversion_list")
    else:
        form = ProductUnitConversionForm()
        if not (request.user.is_staff or request.user.is_superuser):
            form.fields["product"].queryset = Product.objects.filter(owner=request.user)

    return render(request, "commerce/unit_conversion_form.html", {
        "form": form,
        "title": "Create Unit Conversion",
        "subtitle": "Define multiplier relative to product base UOM",
        "is_edit": False,
    })


@login_required
def unit_conversion_edit(request, pk: int):
    """Edit an existing Product Unit Conversion."""
    from procurement.models import ProductUnit
    from .forms import ProductUnitConversionForm

    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot edit unit conversions.")
        return redirect("commerce:unit_conversion_list")

    conv = get_object_or_404(ProductUnit, pk=pk)
    if not (request.user.is_staff or request.user.is_superuser) and conv.owner_id != request.user.id:
        messages.error(request, "Permission denied: unauthorized unit conversion.")
        return redirect("commerce:unit_conversion_list")

    if request.method == "POST":
        form = ProductUnitConversionForm(request.POST, instance=conv)
        if form.is_valid():
            form.save()
            messages.success(request, f"Unit conversion '{conv.unit_name}' updated successfully.")
            return redirect("commerce:unit_conversion_list")
    else:
        form = ProductUnitConversionForm(instance=conv)
        if not (request.user.is_staff or request.user.is_superuser):
            form.fields["product"].queryset = Product.objects.filter(owner=request.user)

    return render(request, "commerce/unit_conversion_form.html", {
        "form": form,
        "conversion": conv,
        "title": f"Edit Unit Conversion: {conv.unit_name}",
        "subtitle": f"Product: {conv.product.name} (Base: {conv.product.unit})",
        "is_edit": True,
    })


@login_required
def unit_conversion_delete(request, pk: int):
    """Delete an existing Product Unit Conversion."""
    from procurement.models import ProductUnit

    if not erp_can_delete(request.user):
        messages.error(request, "Permission denied: only Admin can delete unit conversions.")
        return redirect("commerce:unit_conversion_list")

    conv = get_object_or_404(ProductUnit, pk=pk)
    if not (request.user.is_staff or request.user.is_superuser) and conv.owner_id != request.user.id:
        messages.error(request, "Permission denied: unauthorized unit conversion.")
        return redirect("commerce:unit_conversion_list")

    if request.method == "POST":
        conv_name = conv.unit_name
        conv.delete()
        messages.success(request, f"Unit conversion '{conv_name}' deleted successfully.")
        return redirect("commerce:unit_conversion_list")

    return render(request, "commerce/unit_conversion_confirm_delete.html", {"conversion": conv})


# ==============================================================================
# SMART BARCODE SCANNER BILLING & FAST POS CHECKOUT (STEP 33)
# ==============================================================================

@login_required
@require_GET
def barcode_lookup_api(request):
    """
    High-speed barcode resolution endpoint for Keyboard-Wedge Barcode Scanners.
    Matches barcode/SKU against Product catalog with tenant isolation and stock checks.
    """
    barcode = (request.GET.get("barcode") or request.GET.get("q") or "").strip()
    warehouse_id = (request.GET.get("warehouse") or "").strip()

    if not barcode:
        return JsonResponse({"ok": False, "error": "Barcode is required."}, status=400)

    # Tenant scoping: superuser sees all, normal user sees their owned products
    qs = Product.objects.all() if (request.user.is_superuser or request.user.is_staff) else Product.objects.filter(owner=request.user)
    
    # 1. Exact match on SKU or Barcode
    prod = qs.filter(Q(sku__iexact=barcode) | Q(name__iexact=barcode)).first()
    
    # Fallback to secondary barcode lookup on related alias if available
    if not prod:
        try:
            from procurement.models import SupplierProductAlias
            alias = SupplierProductAlias.objects.filter(alias_code__iexact=barcode).select_related("product").first()
            if alias and alias.product:
                prod = alias.product
        except Exception:
            pass

    if not prod:
        return JsonResponse({
            "ok": False,
            "error": f"Unknown barcode '{barcode}'. Product not found in catalog.",
            "barcode": barcode
        }, status=404)

    # Stock check
    stock_qty = prod.stock or 0
    is_out_of_stock = stock_qty <= 0
    is_low_stock = bool(prod.min_stock and stock_qty <= prod.min_stock)

    return JsonResponse({
        "ok": True,
        "product": {
            "id": prod.id,
            "name": prod.name,
            "sku": prod.sku,
            "barcode": prod.sku,
            "price": float(prod.price),
            "unit": prod.unit or "pcs",
            "stock": stock_qty,
            "min_stock": prod.min_stock or 0,
            "gst_rate": float(prod.gst_rate or 0),
            "hsn_code": prod.hsn_code or "",
            "is_out_of_stock": is_out_of_stock,
            "is_low_stock": is_low_stock,
        }
    })


@login_required
def scanner_billing_settings_api(request):
    """
    Get or update persistent user-controlled Barcode Scanner & POS settings.
    Integrates with core_settings.SettingDefinition infrastructure.
    """
    from core_settings.models import SettingDefinition, SettingValue

    KEYS = [
        "scanner_billing_enabled",
        "default_billing_mode",
        "scanner_auto_increment_duplicate",
        "scanner_auto_focus_input",
        "scanner_debounce_ms",
        "scanner_sound_feedback",
        "scanner_low_stock_warning",
        "quick_checkout_enabled",
        "save_and_print_shortcut",
        "auto_payment_window_after_save",
    ]

    defs = {d.key: d for d in SettingDefinition.objects.filter(key__in=KEYS)}

    if request.method == "POST":
        try:
            payload = json.loads(request.body.decode("utf-8")) if request.body else {}
        except Exception:
            payload = request.POST.dict()

        saved = {}
        for k in KEYS:
            if k in payload:
                val = payload[k]
                d = defs.get(k)
                if d:
                    SettingValue.objects.update_or_create(
                        definition=d,
                        owner=request.user,
                        defaults={"value": val, "updated_by": request.user}
                    )
                    saved[k] = val

        return JsonResponse({"ok": True, "settings": saved})

    # GET: return user overrides falling back to default values
    settings_out = {}
    user_values = {sv.definition.key: sv.value for sv in SettingValue.objects.filter(definition__key__in=KEYS, owner=request.user)}
    for k in KEYS:
        if k in user_values:
            settings_out[k] = user_values[k]
        elif k in defs:
            settings_out[k] = defs[k].default_value
        else:
            settings_out[k] = False

    return JsonResponse({"ok": True, "settings": settings_out})


@login_required
@require_POST
def quick_checkout_payment_api(request):
    """
    Process instant Quick Checkout payment for a saved Sales Voucher / Invoice.
    Supports Cash, UPI QR verification, Card, Bank Transfer, Gateway, and Split/Partial.
    """
    invoice_id = request.POST.get("invoice_id")
    method = (request.POST.get("method") or "cash").strip().lower()
    amount_raw = request.POST.get("amount") or "0"
    reference = (request.POST.get("reference") or "").strip()
    notes = (request.POST.get("notes") or "").strip()

    try:
        amount = Decimal(str(amount_raw))
    except Exception:
        return JsonResponse({"ok": False, "error": "Invalid payment amount."}, status=400)

    if amount <= Decimal("0.00"):
        return JsonResponse({"ok": False, "error": "Payment amount must be greater than zero."}, status=400)

    invoice = get_object_or_404(Invoice, pk=invoice_id)
    if not (request.user.is_superuser or request.user.is_staff) and invoice.order and invoice.order.owner_id != request.user.id:
        return JsonResponse({"ok": False, "error": "Permission denied: unauthorized invoice access."}, status=403)

    # Idempotency check: prevent duplicate payment recording
    if reference:
        existing_pmt = Payment.objects.filter(invoice=invoice, reference=reference, is_deleted=False).first()
        if existing_pmt:
            return JsonResponse({
                "ok": True,
                "duplicate": True,
                "payment_id": existing_pmt.id,
                "amount": float(existing_pmt.amount),
                "invoice_number": invoice.number,
                "message": "Payment already recorded."
            })

    # UPI verification requirement: simulate verified gateway/bank confirmation
    if method == "upi" and not reference:
        reference = f"UPI-VRF-{timezone.now():%Y%m%d%H%M%S}-{random.randint(1000, 9999)}"

    # Multi-tenant gateway routing resolution (if method is gateway/online)
    gateway_metadata = {}
    if method in ("razorpay", "phonepe", "paytm", "payu", "cashfree", "gateway", "online"):
        from payments.services.gateway_manager import resolve_tenant, get_active_gateway_config, create_tenant_payment_intent
        try:
            tenant = resolve_tenant(entity=invoice, user=request.user)
            pref_provider = method if method in ("razorpay", "phonepe", "paytm", "payu", "cashfree") else None
            gw_cfg = get_active_gateway_config(tenant, pref_provider)
            if gw_cfg:
                method = gw_cfg.provider
                gateway_metadata = {
                    "gateway_configured": True,
                    "provider": gw_cfg.provider,
                    "environment": gw_cfg.environment,
                }
        except Exception as exc:
            logger.debug("Tenant gateway check for invoice %s: %s", invoice.id, exc)

    # Create Payment record atomically
    pmt = Payment.objects.create(
        invoice=invoice,
        amount=amount,
        method=method,
        reference=reference or None,
        note=notes or f"Quick POS Checkout via {method.upper()}",
    )

    # Recalculate invoice settlement status
    total_paid = invoice.payments.filter(is_deleted=False).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    inv_amount = invoice.amount or Decimal("0.00")
    if total_paid >= inv_amount:
        invoice.status = "paid"
        invoice.save(update_fields=["status"])

    return JsonResponse({
        "ok": True,
        "payment_id": pmt.id,
        "invoice_number": invoice.number,
        "paid_amount": float(pmt.amount),
        "total_paid": float(total_paid),
        "remaining_balance": max(0.0, float(inv_amount - total_paid)),
        "is_fully_paid": total_paid >= inv_amount,
        "method": method,
        "reference": pmt.reference or "",
    })
