from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import redirect, render

from printer_config.models import PrintDocumentType, PrintTemplate, PrinterConfig, UserPrintTemplate
from printer_config.services.document_resolver import DocumentTemplateResolver


@login_required
def document_templates_settings(request):
    """Per-category independent document template assignment & Universal Studio."""
    import json
    import re
    import time
    from django.http import HttpResponse, JsonResponse
    from printer_config.services.document_resolver import (
        DocumentContextBuilder,
        DocumentTemplateRenderer,
    )
    from django.utils import timezone
    from printer_config.services.design_system import (
        DESIGN_TOKENS,
        LOCALE_PROFILES,
        format_locale_date,
        get_locale_profile,
    )
    from printer_config.services.layout_engine import THEME_PRESETS

    valid_types = {choice[0] for choice in PrintDocumentType.choices}

    # Live A4 preview endpoint (reuses DocumentContextBuilder + DocumentTemplateRenderer)
    if request.method == "GET" and request.GET.get("preview") == "1":
        doc_type = (request.GET.get("document_type") or PrintDocumentType.INVOICE).strip()
        if doc_type not in valid_types:
            doc_type = PrintDocumentType.INVOICE
        tpl_id = request.GET.get("template_id")
        tpl = None
        if tpl_id:
            tpl = PrintTemplate.objects.filter(id=tpl_id, document_type=doc_type, is_active=True).first()
        if not tpl:
            tpl = DocumentTemplateResolver.resolve(document_category=doc_type, user=request.user)
        studio_cfg = tpl.json_config.get("studio", {}) if tpl and isinstance(tpl.json_config, dict) else {}
        primary_color = (request.GET.get("primary_color") or studio_cfg.get("primary_color") or "").strip()
        if not re.match(r"^#[0-9A-Fa-f]{6}$", primary_color):
            primary_color = DESIGN_TOKENS["colors"]["primary"]
        locale_profile = get_locale_profile(request.GET.get("locale") or studio_cfg.get("locale"))
        preview_samples = {
            PrintDocumentType.INVOICE: ("INV-DEMO-001", "1,180.00"),
            PrintDocumentType.RECEIPT: ("REC-DEMO-001", "2,500.00"),
            PrintDocumentType.PAYMENT_RECEIPT: ("PMT-DEMO-001", "2,500.00"),
            PrintDocumentType.ESTIMATE: ("EST-DEMO-001", "15,400.00"),
            PrintDocumentType.ORDER_SLIP: ("ORD-DEMO-001", "4,200.00"),
            PrintDocumentType.PURCHASE_BILL: ("PO-DEMO-001", "8,900.00"),
            PrintDocumentType.SALES_BILL: ("SAL-DEMO-001", "3,600.00"),
            PrintDocumentType.VOUCHER: ("VCH-DEMO-001", "1,500.00"),
            PrintDocumentType.CASH_MEMO: ("CSH-DEMO-001", "750.00"),
        }
        sample_no, sample_total = preview_samples.get(
            doc_type, (f"{doc_type[:3].upper()}-DEMO-001", "1,000.00")
        )
        doc_label = dict(PrintDocumentType.choices).get(doc_type, "Document")
        ctx = DocumentContextBuilder.build(
            document_category=doc_type,
            extra={
                "document_title": doc_label,
                "document_number": sample_no,
                "document_date": format_locale_date(timezone.localdate(), locale_profile["code"]),
                "total_amount": sample_total,
                "company": {
                    "name": "JaisTech Business Solutions (Demo)",
                    "gstin": "27AABCU9603R1ZM",
                    "address": "Demo Business Park, Sector 18, Gurugram",
                    "phone": "+91-98000-00000",
                    "email": "demo@jaistech.local",
                },
                "party": {
                    "name": "Demo Customer Enterprises",
                    "gstin": "29ABCDE1234F1Z5",
                    "address": "123 Demo Market Road, Bengaluru",
                },
                "primary_color": primary_color,
                "locale_profile": locale_profile,
                "studio_preview": True,
            },
        )
        if tpl is None:
            html = (
                f"<div class='p-4' style='font-family:Inter,sans-serif;'>"
                f"<h2 style='color:{primary_color};margin:0 0 8px 0;'>{doc_label}</h2>"
                f"<p>No active template configured for category <strong>{doc_type}</strong>.</p>"
                f"<p>Sample No: {sample_no} | Total: {sample_total}</p>"
                f"</div>"
            )
        else:
            html = DocumentTemplateRenderer.render(
                template_obj=tpl,
                fallback_template="printer/retail_invoice.html",
                context=ctx,
            )
        if "<!doctype" not in (html or "")[:200].lower():
            html = (
                f"<!DOCTYPE html><html lang=\"en\" dir=\"{locale_profile['direction']}\">"
                "<head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
                f"<style>:root{{--studio-primary:{primary_color};}}</style></head><body>{html}</body></html>"
            )
        return HttpResponse(html)

    if request.method == "GET" and request.GET.get("preview_render") == "1":
        from decimal import Decimal
        from commerce.models import Invoice
        from printer_config.services.document_resolver import (
            DocumentContextBuilder,
            DocumentTemplateRenderer,
            DocumentTemplateResolver,
        )
        cat = (request.GET.get("category") or PrintDocumentType.INVOICE).strip()
        tid = request.GET.get("template_id")
        tpl_obj = None
        if tid and str(tid).isdigit():
            cand = PrintTemplate.objects.filter(id=int(tid), is_active=True).first()
            if cand:
                owner_id = cand.created_by_id or (
                    cand.json_config.get("owner_user_id") if isinstance(cand.json_config, dict) else None
                )
                if owner_id is None or owner_id == request.user.id:
                    tpl_obj = cand
        if tpl_obj is None:
            tpl_obj = DocumentTemplateResolver.resolve(document_category=cat, user=request.user)
        doc_id = request.GET.get("doc_id")
        inv_qs = Invoice.objects.filter(order__owner=request.user).select_related("order", "order__party", "order__owner").prefetch_related("order__items__product")
        inv = inv_qs.filter(id=int(doc_id)).first() if (doc_id and str(doc_id).isdigit()) else inv_qs.order_by("-id").first()
        if not inv:
            return JsonResponse({"ok": False, "error": "No invoice found for preview"}, status=404)
        order = inv.order
        items = list(order.items.all()) if order else []
        party = order.party if order else None
        subtotal = sum((it.line_total() for it in items), Decimal("0.00"))
        tax_amt = getattr(order, "tax_amount", Decimal("0.00")) or Decimal("0.00")
        disc_amt = getattr(order, "discount_amount", Decimal("0.00")) or Decimal("0.00")
        grand_total = inv.amount if inv.amount is not None else (subtotal + tax_amt - disc_amt)
        ctx = DocumentContextBuilder.build(
            document_category=cat,
            user=request.user,
            extra={
                "invoice": inv,
                "order": order,
                "items": items,
                "party": party,
                "customer": party,
                "invoice_number": inv.number,
                "invoice_date": inv.created_at,
                "document_number": inv.number,
                "document_date": inv.created_at,
                "document_title": "Invoice",
                "subtotal": subtotal,
                "tax": tax_amt,
                "tax_amount": tax_amt,
                "discount_amount": disc_amt,
                "total": grand_total,
                "total_amount": grand_total,
                "grand_total": grand_total,
            },
        )
        html_out = DocumentTemplateRenderer.render(
            template_obj=tpl_obj,
            fallback_template="commerce/invoice_print.html",
            context=ctx,
        )
        return JsonResponse({
            "ok": True,
            "html": html_out,
            "doc_id": inv.id,
            "doc_number": inv.number,
            "template_id": tpl_obj.id if tpl_obj else None,
        })

    if request.method == "POST":
        action = (request.POST.get("action") or "set_active").strip()
        doc_type = (request.POST.get("document_type") or "").strip()
        tpl_id = request.POST.get("template_id")

        if action == "unset" and doc_type in valid_types:
            UserPrintTemplate.objects.filter(user=request.user, document_type=doc_type).delete()
            messages.success(request, f"Reset {doc_type} to system default.")
        elif action == "duplicate" and tpl_id:
            tpl = PrintTemplate.objects.filter(id=tpl_id, is_active=True).first()
            if tpl:
                cfg = dict(tpl.json_config) if isinstance(tpl.json_config, dict) else {}
                cfg["owner_user_id"] = request.user.id
                copy_tpl = PrintTemplate.objects.create(
                    name=f"{tpl.name} (Copy)",
                    slug=f"studio-u{request.user.id}-dup-{tpl.id}-{int(time.time())}",
                    document_type=tpl.document_type,
                    html_template=tpl.html_template,
                    css_template=tpl.css_template,
                    json_config=cfg,
                    is_active=True,
                    is_admin_approved=True,
                )
                messages.success(request, f"Duplicated template as {copy_tpl.name}.")
        elif action == "delete" and tpl_id:
            tpl = PrintTemplate.objects.filter(id=tpl_id).first()
            if tpl and isinstance(tpl.json_config, dict) and tpl.json_config.get("owner_user_id") == request.user.id:
                UserPrintTemplate.objects.filter(user=request.user, template=tpl).delete()
                tpl.delete()
                messages.success(request, "Deleted your custom template.")
            else:
                messages.error(request, "You can only delete your own custom templates.")
        elif action == "save_studio" and doc_type in valid_types and tpl_id:
            tpl = PrintTemplate.objects.filter(id=tpl_id, document_type=doc_type, is_active=True).first()
            if tpl:
                primary_color = (request.POST.get("primary_color") or "").strip()
                if not re.match(r"^#[0-9A-Fa-f]{6}$", primary_color):
                    primary_color = DESIGN_TOKENS["colors"]["primary"]
                locale_code = get_locale_profile(request.POST.get("locale"))["code"]
                try:
                    studio_options = json.loads(request.POST.get("studio_options") or "{}")
                    if not isinstance(studio_options, dict):
                        studio_options = {}
                except (TypeError, ValueError):
                    studio_options = {}

                cfg = dict(tpl.json_config) if isinstance(tpl.json_config, dict) else {}
                cfg["studio"] = {
                    "primary_color": primary_color,
                    "locale": locale_code,
                    "options": studio_options,
                }
                if cfg.get("owner_user_id") == request.user.id:
                    tpl.json_config = cfg
                    tpl.save(update_fields=["json_config"])
                    target_tpl = tpl
                else:
                    cfg["owner_user_id"] = request.user.id
                    custom_slug = f"studio-u{request.user.id}-{doc_type}-custom"
                    target_tpl, _ = PrintTemplate.objects.update_or_create(
                        slug=custom_slug,
                        defaults={
                            "name": f"{tpl.name} (Custom)",
                            "document_type": doc_type,
                            "html_template": tpl.html_template,
                            "css_template": tpl.css_template,
                            "json_config": cfg,
                            "is_active": True,
                            "is_admin_approved": True,
                            "created_by": request.user,
                        },
                    )
                UserPrintTemplate.objects.filter(user=request.user, document_type=doc_type).update(is_default=False)
                UserPrintTemplate.objects.update_or_create(
                    user=request.user,
                    document_type=doc_type,
                    template=target_tpl,
                    defaults={"is_default": True},
                )
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return JsonResponse({"ok": True, "template_id": target_tpl.id, "template_name": target_tpl.name, "document_type": doc_type})
                messages.success(request, f"Saved {doc_type} studio configuration ({target_tpl.name}).")
        elif doc_type in valid_types and tpl_id:
            tpl = PrintTemplate.objects.filter(id=tpl_id, document_type=doc_type, is_active=True).first()
            if tpl:
                UserPrintTemplate.objects.filter(user=request.user, document_type=doc_type).update(is_default=False)
                UserPrintTemplate.objects.update_or_create(
                    user=request.user,
                    document_type=doc_type,
                    template=tpl,
                    defaults={"is_default": True},
                )
                messages.success(request, f"Updated {doc_type} template to {tpl.name}.")
        return redirect("document_templates_settings")

    categories = []
    from printer_config.services.document_resolver import DocumentTemplateResolver
    active_count = 0
    for code, label in PrintDocumentType.choices:
        available = DocumentTemplateResolver.list_available(document_category=code, user=request.user)
        active = DocumentTemplateResolver.resolve(document_category=code, user=request.user)
        if active:
            active_count += 1
        categories.append(
            {
                "code": code,
                "label": label,
                "available": available,
                "active": active,
            }
        )
    return render(
        request,
        "printer_config/document_templates_settings.html",
        {
            "categories": categories,
            "theme_presets": THEME_PRESETS,
            "active_count": active_count,
            "total_presets": len(THEME_PRESETS),
        },
    )


@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def admin_document_templates(request):
    """Admin Template Management Center: create & publish templates per category."""
    if request.method == "GET" and request.GET.get("preview_render") == "1":
        from decimal import Decimal
        from commerce.models import Invoice
        from printer_config.services.document_resolver import (
            DocumentContextBuilder,
            DocumentTemplateRenderer,
            DocumentTemplateResolver,
        )
        cat = (request.GET.get("category") or PrintDocumentType.INVOICE).strip()
        tid = request.GET.get("template_id")
        tpl_obj = None
        if tid and str(tid).isdigit():
            cand = PrintTemplate.objects.filter(id=int(tid), is_active=True).first()
            if cand:
                owner_id = cand.created_by_id or (
                    cand.json_config.get("owner_user_id") if isinstance(cand.json_config, dict) else None
                )
                if owner_id is None or owner_id == request.user.id:
                    tpl_obj = cand
        if tpl_obj is None:
            tpl_obj = DocumentTemplateResolver.resolve(document_category=cat, user=request.user)
        doc_id = request.GET.get("doc_id")
        inv_qs = Invoice.objects.filter(order__owner=request.user).select_related("order", "order__party", "order__owner").prefetch_related("order__items__product")
        inv = inv_qs.filter(id=int(doc_id)).first() if (doc_id and str(doc_id).isdigit()) else inv_qs.order_by("-id").first()
        if not inv:
            return JsonResponse({"ok": False, "error": "No invoice found for preview"}, status=404)
        order = inv.order
        items = list(order.items.all()) if order else []
        party = order.party if order else None
        subtotal = sum((it.line_total() for it in items), Decimal("0.00"))
        tax_amt = getattr(order, "tax_amount", Decimal("0.00")) or Decimal("0.00")
        disc_amt = getattr(order, "discount_amount", Decimal("0.00")) or Decimal("0.00")
        grand_total = inv.amount if inv.amount is not None else (subtotal + tax_amt - disc_amt)
        ctx = DocumentContextBuilder.build(
            document_category=cat,
            user=request.user,
            extra={
                "invoice": inv,
                "order": order,
                "items": items,
                "party": party,
                "customer": party,
                "invoice_number": inv.number,
                "invoice_date": inv.created_at,
                "document_number": inv.number,
                "document_date": inv.created_at,
                "document_title": "Invoice",
                "subtotal": subtotal,
                "tax": tax_amt,
                "tax_amount": tax_amt,
                "discount_amount": disc_amt,
                "total": grand_total,
                "total_amount": grand_total,
                "grand_total": grand_total,
            },
        )
        html_out = DocumentTemplateRenderer.render(
            template_obj=tpl_obj,
            fallback_template="commerce/invoice_print.html",
            context=ctx,
        )
        return JsonResponse({
            "ok": True,
            "html": html_out,
            "doc_id": inv.id,
            "doc_number": inv.number,
            "template_id": tpl_obj.id if tpl_obj else None,
        })

    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        doc_type = (request.POST.get("document_type") or "").strip()
        html_template = (request.POST.get("html_template") or "").strip()
        is_active = request.POST.get("is_active") == "on"
        valid_types = {choice[0] for choice in PrintDocumentType.choices}
        if name and doc_type in valid_types:
            PrintTemplate.objects.create(
                name=name,
                document_type=doc_type,
                html_template=html_template or f"<div>{{{{ document_category }}}} - {name}</div>",
                is_active=is_active,
                created_by=request.user,
            )
            messages.success(request, f"Published template '{name}' for {doc_type}.")
        return redirect("admin_document_templates")

    templates = PrintTemplate.objects.all().order_by("document_type", "-is_default", "name")
    return render(
        request,
        "printer_config/admin_document_templates.html",
        {"templates": templates, "doc_types": PrintDocumentType.choices},
    )


@login_required
def print_settings_view(request):
    """Paper size & printer management per user."""
    if request.method == "GET" and request.GET.get("preview_render") == "1":
        from decimal import Decimal
        from commerce.models import Invoice
        from printer_config.services.document_resolver import (
            DocumentContextBuilder,
            DocumentTemplateRenderer,
            DocumentTemplateResolver,
        )
        cat = (request.GET.get("category") or PrintDocumentType.INVOICE).strip()
        tid = request.GET.get("template_id")
        tpl_obj = None
        if tid and str(tid).isdigit():
            cand = PrintTemplate.objects.filter(id=int(tid), is_active=True).first()
            if cand:
                owner_id = cand.created_by_id or (
                    cand.json_config.get("owner_user_id") if isinstance(cand.json_config, dict) else None
                )
                if owner_id is None or owner_id == request.user.id:
                    tpl_obj = cand
        if tpl_obj is None:
            tpl_obj = DocumentTemplateResolver.resolve(document_category=cat, user=request.user)
        doc_id = request.GET.get("doc_id")
        inv_qs = Invoice.objects.filter(order__owner=request.user).select_related("order", "order__party", "order__owner").prefetch_related("order__items__product")
        inv = inv_qs.filter(id=int(doc_id)).first() if (doc_id and str(doc_id).isdigit()) else inv_qs.order_by("-id").first()
        if not inv:
            return JsonResponse({"ok": False, "error": "No invoice found for preview"}, status=404)
        order = inv.order
        items = list(order.items.all()) if order else []
        party = order.party if order else None
        subtotal = sum((it.line_total() for it in items), Decimal("0.00"))
        tax_amt = getattr(order, "tax_amount", Decimal("0.00")) or Decimal("0.00")
        disc_amt = getattr(order, "discount_amount", Decimal("0.00")) or Decimal("0.00")
        grand_total = inv.amount if inv.amount is not None else (subtotal + tax_amt - disc_amt)
        ctx = DocumentContextBuilder.build(
            document_category=cat,
            user=request.user,
            extra={
                "invoice": inv,
                "order": order,
                "items": items,
                "party": party,
                "customer": party,
                "invoice_number": inv.number,
                "invoice_date": inv.created_at,
                "document_number": inv.number,
                "document_date": inv.created_at,
                "document_title": "Invoice",
                "subtotal": subtotal,
                "tax": tax_amt,
                "tax_amount": tax_amt,
                "discount_amount": disc_amt,
                "total": grand_total,
                "total_amount": grand_total,
                "grand_total": grand_total,
            },
        )
        html_out = DocumentTemplateRenderer.render(
            template_obj=tpl_obj,
            fallback_template="commerce/invoice_print.html",
            context=ctx,
        )
        return JsonResponse({
            "ok": True,
            "html": html_out,
            "doc_id": inv.id,
            "doc_number": inv.number,
            "template_id": tpl_obj.id if tpl_obj else None,
        })

    if request.method == "POST":
        model_name = (request.POST.get("model_name") or "Default Printer").strip()
        printer_type = (request.POST.get("printer_type") or PrinterConfig.PrinterType.A4).strip()
        valid_types = {c[0] for c in PrinterConfig.PrinterType.choices}
        if printer_type in valid_types:
            PrinterConfig.objects.filter(user=request.user).update(is_default=False)
            PrinterConfig.objects.create(
                user=request.user,
                model_name=model_name,
                printer_type=printer_type,
                connection_type=PrinterConfig.ConnectionType.USB,
                include_logo=request.POST.get("include_logo") == "on",
                include_qr=request.POST.get("include_qr") == "on",
                is_default=True,
            )
            messages.success(request, f"Saved default print profile: {model_name} ({printer_type}).")
        return redirect("print_settings_view")

    configs = PrinterConfig.objects.filter(user=request.user).order_by("-is_default", "model_name")
    default_config = configs.filter(is_default=True).first() or configs.first()
    return render(
        request,
        "printer_config/print_settings.html",
        {
            "configs": configs,
            "default_config": default_config,
            "printer_types": PrinterConfig.PrinterType.choices,
        },
    )


@login_required
def template_designer_view(request):
    """Advanced Document Template Designer with DB persistence per user & category."""
    import json
    from django.http import JsonResponse
    from content_studio.models import DesignProject
    from printer_config.services.custom_fields import SUPPORTED_FIELD_TYPES, SUPPORTED_PAGE_SIZES
    from printer_config.services.document_resolver import DocumentContextBuilder, DocumentTemplateRenderer, DocumentTemplateResolver

    if request.method == "GET" and request.GET.get("design_projects") == "1":
        projects = list(
            DesignProject.objects.filter(owner=request.user)
            .order_by("-updated_at")
            .values("id", "title", "status", "width", "height")
        )
        return JsonResponse({"ok": True, "projects": projects})

    if request.method == "POST" and request.POST.get("action") == "link_design_project":
        tid = request.POST.get("template_id")
        pid = request.POST.get("design_project_id") or ""
        tpl_obj = PrintTemplate.objects.filter(id=tid, is_active=True).first() if (tid and str(tid).isdigit()) else None
        if not tpl_obj:
            return JsonResponse({"ok": False, "error": "Template not found."}, status=404)
        owner_id = tpl_obj.created_by_id or (
            tpl_obj.json_config.get("owner_user_id") if isinstance(tpl_obj.json_config, dict) else None
        )
        if owner_id is not None and owner_id != request.user.id and not request.user.is_superuser:
            return JsonResponse({"ok": False, "error": "Forbidden template."}, status=403)
        if pid == "":
            tpl_obj.design_project = None
            tpl_obj.save(update_fields=["design_project"])
            return JsonResponse({"ok": True, "template_id": tpl_obj.id, "design_project_id": None})
        if not str(pid).isdigit():
            return JsonResponse({"ok": False, "error": "Invalid DesignProject ID."}, status=400)
        proj = DesignProject.objects.filter(id=int(pid)).first()
        if not proj:
            return JsonResponse({"ok": False, "error": "DesignProject not found."}, status=404)
        if proj.owner_id != request.user.id and not request.user.is_superuser:
            return JsonResponse({"ok": False, "error": "Forbidden DesignProject."}, status=403)
        tpl_obj.design_project = proj
        tpl_obj.save(update_fields=["design_project"])
        return JsonResponse({"ok": True, "template_id": tpl_obj.id, "design_project_id": proj.id, "design_project_title": proj.title})
    if request.method == "GET" and request.GET.get("preview_render") == "1":
        from decimal import Decimal
        from commerce.models import Invoice
        from printer_config.services.document_resolver import (
            DocumentContextBuilder,
            DocumentTemplateRenderer,
            DocumentTemplateResolver,
        )
        cat = (request.GET.get("category") or PrintDocumentType.INVOICE).strip()
        tid = request.GET.get("template_id")
        tpl_obj = None
        if tid and str(tid).isdigit():
            cand = PrintTemplate.objects.filter(id=int(tid), is_active=True).first()
            if cand:
                owner_id = cand.created_by_id or (
                    cand.json_config.get("owner_user_id") if isinstance(cand.json_config, dict) else None
                )
                if owner_id is None or owner_id == request.user.id:
                    tpl_obj = cand
        if tpl_obj is None:
            tpl_obj = DocumentTemplateResolver.resolve(document_category=cat, user=request.user)
        doc_id = request.GET.get("doc_id")
        inv_qs = Invoice.objects.filter(order__owner=request.user).select_related("order", "order__party", "order__owner").prefetch_related("order__items__product")
        inv = inv_qs.filter(id=int(doc_id)).first() if (doc_id and str(doc_id).isdigit()) else inv_qs.order_by("-id").first()
        if not inv:
            return JsonResponse({"ok": False, "error": "No invoice found for preview"}, status=404)
        order = inv.order
        items = list(order.items.all()) if order else []
        party = order.party if order else None
        subtotal = sum((it.line_total() for it in items), Decimal("0.00"))
        tax_amt = getattr(order, "tax_amount", Decimal("0.00")) or Decimal("0.00")
        disc_amt = getattr(order, "discount_amount", Decimal("0.00")) or Decimal("0.00")
        grand_total = inv.amount if inv.amount is not None else (subtotal + tax_amt - disc_amt)
        ctx = DocumentContextBuilder.build(
            document_category=cat,
            user=request.user,
            extra={
                "invoice": inv,
                "order": order,
                "items": items,
                "party": party,
                "customer": party,
                "invoice_number": inv.number,
                "invoice_date": inv.created_at,
                "document_number": inv.number,
                "document_date": inv.created_at,
                "document_title": "Invoice",
                "subtotal": subtotal,
                "tax": tax_amt,
                "tax_amount": tax_amt,
                "discount_amount": disc_amt,
                "total": grand_total,
                "total_amount": grand_total,
                "grand_total": grand_total,
            },
        )
        html_out = DocumentTemplateRenderer.render(
            template_obj=tpl_obj,
            fallback_template="commerce/invoice_print.html",
            context=ctx,
        )
        return JsonResponse({
            "ok": True,
            "html": html_out,
            "doc_id": inv.id,
            "doc_number": inv.number,
            "template_id": tpl_obj.id if tpl_obj else None,
        })


    if request.method == "GET" and request.GET.get("preview_render") == "1":
        from decimal import Decimal
        from commerce.models import Invoice
        from printer_config.services.document_resolver import (
            DocumentContextBuilder,
            DocumentTemplateRenderer,
            DocumentTemplateResolver,
        )
        cat = (request.GET.get("category") or PrintDocumentType.INVOICE).strip()
        tid = request.GET.get("template_id")
        tpl_obj = None
        if tid and str(tid).isdigit():
            cand = PrintTemplate.objects.filter(id=int(tid), is_active=True).first()
            if cand:
                owner_id = cand.created_by_id or (
                    cand.json_config.get("owner_user_id") if isinstance(cand.json_config, dict) else None
                )
                if owner_id is None or owner_id == request.user.id:
                    tpl_obj = cand
        if tpl_obj is None:
            tpl_obj = DocumentTemplateResolver.resolve(document_category=cat, user=request.user)
        doc_id = request.GET.get("doc_id")
        inv_qs = Invoice.objects.filter(order__owner=request.user).select_related("order", "order__party", "order__owner").prefetch_related("order__items__product")
        inv = inv_qs.filter(id=int(doc_id)).first() if (doc_id and str(doc_id).isdigit()) else inv_qs.order_by("-id").first()
        if not inv:
            return JsonResponse({"ok": False, "error": "No invoice found for preview"}, status=404)
        order = inv.order
        items = list(order.items.all()) if order else []
        party = order.party if order else None
        subtotal = sum((it.line_total() for it in items), Decimal("0.00"))
        tax_amt = getattr(order, "tax_amount", Decimal("0.00")) or Decimal("0.00")
        disc_amt = getattr(order, "discount_amount", Decimal("0.00")) or Decimal("0.00")
        grand_total = inv.amount if inv.amount is not None else (subtotal + tax_amt - disc_amt)
        ctx = DocumentContextBuilder.build(
            document_category=cat,
            user=request.user,
            extra={
                "invoice": inv,
                "order": order,
                "items": items,
                "party": party,
                "customer": party,
                "invoice_number": inv.number,
                "invoice_date": inv.created_at,
                "document_number": inv.number,
                "document_date": inv.created_at,
                "document_title": "Invoice",
                "subtotal": subtotal,
                "tax": tax_amt,
                "tax_amount": tax_amt,
                "discount_amount": disc_amt,
                "total": grand_total,
                "total_amount": grand_total,
                "grand_total": grand_total,
            },
        )
        html_out = DocumentTemplateRenderer.render(
            template_obj=tpl_obj,
            fallback_template="commerce/invoice_print.html",
            context=ctx,
        )
        return JsonResponse({
            "ok": True,
            "html": html_out,
            "doc_id": inv.id,
            "doc_number": inv.number,
            "template_id": tpl_obj.id if tpl_obj else None,
        })

    if request.method == "POST":
        try:
            payload = json.loads(request.body.decode("utf-8"))
        except Exception:
            return JsonResponse({"ok": False, "error": "Invalid JSON payload"}, status=400)
        category = (payload.get("category") or "").strip()
        if category not in {c[0] for c in PrintDocumentType.choices}:
            return JsonResponse({"ok": False, "error": "Invalid document category"}, status=400)
        from printer_config.services.layout_engine import validate_layout_payload

        cleaned, err = validate_layout_payload(payload)
        if err:
            return JsonResponse({"ok": False, "error": err}, status=400)
        cleaned["owner_user_id"] = request.user.id
        req_tpl_id = payload.get("template_id")
        existing_tpl = PrintTemplate.objects.filter(id=req_tpl_id, is_active=True).first() if req_tpl_id else None

        if existing_tpl is not None:
            owner_id = existing_tpl.created_by_id or (
                existing_tpl.json_config.get("owner_user_id") if isinstance(existing_tpl.json_config, dict) else None
            )
            if owner_id is not None and owner_id != request.user.id:
                return JsonResponse({"ok": False, "error": "Forbidden"}, status=403)
            if owner_id == request.user.id:
                existing_tpl.name = (payload.get("name") or existing_tpl.name).strip()
                existing_tpl.document_type = category
                if payload.get("html_template"):
                    existing_tpl.html_template = payload["html_template"]
                existing_tpl.json_config = cleaned
                existing_tpl.save()
                tpl = existing_tpl
            else:
                # Clone global template into a user-owned copy
                clone_slug = f"studio-u{request.user.id}-{category}-clone-{existing_tpl.id}"
                tpl, _ = PrintTemplate.objects.update_or_create(
                    slug=clone_slug,
                    defaults={
                        "name": (payload.get("name") or f"{existing_tpl.name} (Custom)").strip(),
                        "document_type": category,
                        "html_template": payload.get("html_template") or existing_tpl.html_template,
                        "css_template": existing_tpl.css_template,
                        "json_config": cleaned,
                        "is_active": True,
                        "is_admin_approved": True,
                        "created_by": request.user,
                    },
                )
        else:
            slug = f"studio-u{request.user.id}-{category}"
            tpl, _ = PrintTemplate.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": (payload.get("name") or f"Studio Design ({category})").strip(),
                    "document_type": category,
                    "html_template": payload.get("html_template") or "<!-- studio-layout -->",
                    "json_config": cleaned,
                    "is_active": True,
                    "is_admin_approved": True,
                    "created_by": request.user,
                },
            )
        UserPrintTemplate.objects.filter(user=request.user, document_type=category).update(is_default=False)
        UserPrintTemplate.objects.update_or_create(
            user=request.user,
            document_type=category,
            template=tpl,
            defaults={"is_default": True},
        )
        return JsonResponse({"ok": True, "template_id": tpl.id, "category": category})

    selected_category = (request.GET.get("category") or PrintDocumentType.INVOICE).strip()
    if selected_category not in {c[0] for c in PrintDocumentType.choices}:
        selected_category = PrintDocumentType.INVOICE
    available_templates = list(
        DocumentTemplateResolver.list_available(document_category=selected_category, user=request.user)
    )
    req_tpl_id = request.GET.get("template_id")
    selected_template = None
    if req_tpl_id:
        cand = PrintTemplate.objects.filter(id=req_tpl_id, is_active=True).first()
        if cand:
            owner_id = cand.created_by_id or (
                cand.json_config.get("owner_user_id") if isinstance(cand.json_config, dict) else None
            )
            if owner_id is None or owner_id == request.user.id:
                selected_template = cand
    if selected_template is None:
        selected_template = DocumentTemplateResolver.resolve(document_category=selected_category, user=request.user)

    gallery_templates = [
        {
            "id": t.id,
            "name": t.name,
            "slug": t.slug,
            "document_type": t.document_type,
            "is_global": t.created_by_id is None,
            "is_owned": t.created_by_id == request.user.id,
        }
        for t in available_templates
    ]

    saved_designs = {}
    for upt in UserPrintTemplate.objects.filter(user=request.user).select_related("template"):
        if upt.template and isinstance(upt.template.json_config, dict) and upt.template.json_config.get("elements"):
            saved_designs[upt.document_type] = upt.template.json_config

    return render(
        request,
        "printer_config/template_designer.html",
        {
            "doc_types": PrintDocumentType.choices,
            "field_types": SUPPORTED_FIELD_TYPES,
            "page_sizes": SUPPORTED_PAGE_SIZES,
            "saved_designs_json": json.dumps(saved_designs),
            "selected_category": selected_category,
            "available_templates": available_templates,
            "selected_template": selected_template,
            "selected_template_id": selected_template.id if selected_template else None,
            "selected_template_config_json": json.dumps(selected_template.json_config if (selected_template and isinstance(selected_template.json_config, dict)) else {}),
            "gallery_templates_json": json.dumps(gallery_templates),
        },
    )


@login_required
def print_devices_view(request):
    """Device Configuration & Channel Assignment Control Center."""
    from printer_config.models import PrinterTestLog
    from printer_config.services.layout_engine import route_device_output

    if request.method == "GET" and request.GET.get("preview_render") == "1":
        from decimal import Decimal
        from commerce.models import Invoice
        from printer_config.services.document_resolver import (
            DocumentContextBuilder,
            DocumentTemplateRenderer,
            DocumentTemplateResolver,
        )
        cat = (request.GET.get("category") or PrintDocumentType.INVOICE).strip()
        tid = request.GET.get("template_id")
        tpl_obj = None
        if tid and str(tid).isdigit():
            cand = PrintTemplate.objects.filter(id=int(tid), is_active=True).first()
            if cand:
                owner_id = cand.created_by_id or (
                    cand.json_config.get("owner_user_id") if isinstance(cand.json_config, dict) else None
                )
                if owner_id is None or owner_id == request.user.id:
                    tpl_obj = cand
        if tpl_obj is None:
            tpl_obj = DocumentTemplateResolver.resolve(document_category=cat, user=request.user)
        doc_id = request.GET.get("doc_id")
        inv_qs = Invoice.objects.filter(order__owner=request.user).select_related("order", "order__party", "order__owner").prefetch_related("order__items__product")
        inv = inv_qs.filter(id=int(doc_id)).first() if (doc_id and str(doc_id).isdigit()) else inv_qs.order_by("-id").first()
        if not inv:
            return JsonResponse({"ok": False, "error": "No invoice found for preview"}, status=404)
        order = inv.order
        items = list(order.items.all()) if order else []
        party = order.party if order else None
        subtotal = sum((it.line_total() for it in items), Decimal("0.00"))
        tax_amt = getattr(order, "tax_amount", Decimal("0.00")) or Decimal("0.00")
        disc_amt = getattr(order, "discount_amount", Decimal("0.00")) or Decimal("0.00")
        grand_total = inv.amount if inv.amount is not None else (subtotal + tax_amt - disc_amt)
        ctx = DocumentContextBuilder.build(
            document_category=cat,
            user=request.user,
            extra={
                "invoice": inv,
                "order": order,
                "items": items,
                "party": party,
                "customer": party,
                "invoice_number": inv.number,
                "invoice_date": inv.created_at,
                "document_number": inv.number,
                "document_date": inv.created_at,
                "document_title": "Invoice",
                "subtotal": subtotal,
                "tax": tax_amt,
                "tax_amount": tax_amt,
                "discount_amount": disc_amt,
                "total": grand_total,
                "total_amount": grand_total,
                "grand_total": grand_total,
            },
        )
        html_out = DocumentTemplateRenderer.render(
            template_obj=tpl_obj,
            fallback_template="commerce/invoice_print.html",
            context=ctx,
        )
        return JsonResponse({
            "ok": True,
            "html": html_out,
            "doc_id": inv.id,
            "doc_number": inv.number,
            "template_id": tpl_obj.id if tpl_obj else None,
        })

    if request.method == "POST":
        action = (request.POST.get("action") or "add").strip()
        if action == "add":
            model_name = (request.POST.get("model_name") or "").strip()
            printer_type = (request.POST.get("printer_type") or PrinterConfig.PrinterType.A4).strip()
            conn_type = (request.POST.get("connection_type") or PrinterConfig.ConnectionType.USB).strip()
            if model_name and printer_type in {c[0] for c in PrinterConfig.PrinterType.choices}:
                PrinterConfig.objects.create(
                    user=request.user,
                    model_name=model_name,
                    printer_type=printer_type,
                    connection_type=conn_type if conn_type in {c[0] for c in PrinterConfig.ConnectionType.choices} else PrinterConfig.ConnectionType.USB,
                    is_default=False,
                )
                messages.success(request, f"Configured device: {model_name} (Status: CONFIGURED / NOT TESTED).")
        elif action == "set_default":
            dev_id = request.POST.get("device_id")
            dev = PrinterConfig.objects.filter(id=dev_id, user=request.user).first()
            if dev:
                PrinterConfig.objects.filter(user=request.user).update(is_default=False)
                dev.is_default = True
                dev.save(update_fields=["is_default"])
                messages.success(request, f"Set {dev.model_name} as default.")
        elif action == "test_connection":
            dev_id = request.POST.get("device_id")
            dev = PrinterConfig.objects.filter(id=dev_id, user=request.user).first()
            if dev:
                PrinterTestLog.objects.create(
                    printer=dev,
                    result="failed",
                    message="Physical hardware/bridge not connected in software-only mode (NOT TESTED).",
                )
                messages.warning(request, f"{dev.model_name}: Hardware bridge unavailable (NOT TESTED).")
        return redirect("print_devices_view")

    devices = PrinterConfig.objects.filter(user=request.user).order_by("-is_default", "model_name")
    default_dev = devices.filter(is_default=True).first() or devices.first()
    channels = [
        route_device_output("invoice", "office", printer_config=default_dev),
        route_device_output("receipt", "pos", printer_config=default_dev),
        route_device_output("receipt", "selfcheckout", printer_config=default_dev),
        route_device_output("invoice", "ecommerce", printer_config=default_dev),
    ]
    return render(
        request,
        "printer_config/print_devices.html",
        {
            "devices": devices,
            "channels": channels,
            "printer_types": PrinterConfig.PrinterType.choices,
            "connection_types": PrinterConfig.ConnectionType.choices,
        },
    )


@login_required
def print_operations_view(request):
    """Print Operations Monitor displaying PrintRenderLog records."""
    from printer_config.models import PrintRenderLog

    logs = PrintRenderLog.objects.filter(user=request.user).order_by("-created_at")[:50]
    return render(request, "printer_config/print_operations.html", {"logs": logs})
