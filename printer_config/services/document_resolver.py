"""
Universal Document Template Resolver & Context Builder.
Guarantees strict per-document-category isolation:
selecting a template for 'invoice' NEVER affects 'order', 'receipt', 'quotation', or 'report'.
"""
from __future__ import annotations

from typing import Any, Optional

from django.db.models import Q
from django.template.loader import render_to_string

from printer_config.models import PrintDocumentType, PrintTemplate, UserPrintTemplate


class DocumentTemplateResolver:
    """Resolve the active template for a specific (user, document_category)."""

    @staticmethod
    def resolve(
        *,
        document_category: str,
        user=None,
        company=None,
    ) -> Optional[PrintTemplate]:
        if not document_category:
            raise ValueError("document_category is required; global template fallback is forbidden.")

        # 1. User-specific assignment for this exact document_category
        if user is not None and getattr(user, "is_authenticated", False):
            assignment = (
                UserPrintTemplate.objects.select_related("template")
                .filter(
                    user=user,
                    document_type=document_category,
                    template__is_active=True,
                )
                .order_by("-is_default", "-updated_at")
                .first()
            )
            if assignment and assignment.template:
                return assignment.template

        # 2. System / global active default for this exact document_category
        return (
            PrintTemplate.objects.filter(
                document_type=document_category,
                is_active=True,
            )
            .order_by("-is_default", "-id")
            .first()
        )

    @staticmethod
    def list_available(*, document_category: str, user=None) -> list[PrintTemplate]:
        """List all active templates for a specific document_category."""
        qs = PrintTemplate.objects.filter(
            document_type=document_category,
            is_active=True,
        )
        if user is not None and getattr(user, "is_authenticated", False):
            qs = qs.filter(Q(created_by__isnull=True) | Q(created_by=user) | Q(created_by__is_superuser=True))
        else:
            qs = qs.filter(Q(created_by__isnull=True) | Q(created_by__is_superuser=True))
        return list(qs.order_by("-is_default", "name"))


class DocumentContextBuilder:
    """Build tenant-isolated context for document rendering."""

    RESERVED_KEYS = frozenset({"document_category", "document", "company", "party"})

    @staticmethod
    def build(*, document_category: str, document_obj: Any = None, company: Any = None, party: Any = None, user: Any = None, extra: dict | None = None) -> dict:
        from printer_config.models import PrinterConfig

        cfg = None
        if user is not None and getattr(user, "is_authenticated", False):
            cfg = (
                PrinterConfig.objects.filter(user=user)
                .order_by("-is_default", "-updated_at")
                .first()
            )
        printer_type = getattr(cfg, "printer_type", PrinterConfig.PrinterType.A4) if cfg else PrinterConfig.PrinterType.A4
        ctx = {
            "document_category": document_category,
            "document": document_obj,
            "company": company,
            "party": party,
            "printer_config": cfg,
            "include_logo": getattr(cfg, "include_logo", True) if cfg else True,
            "include_qr": getattr(cfg, "include_qr", True) if cfg else True,
            "printer_type": printer_type,
            "print_mode": "pos" if printer_type in (PrinterConfig.PrinterType.THERMAL_58, PrinterConfig.PrinterType.THERMAL_80) else "a4",
        }
        if extra:
            for k, v in extra.items():
                if k not in DocumentContextBuilder.RESERVED_KEYS:
                    ctx[k] = v
        return ctx


def _inject_serial_number_column(html: str) -> str:
    """Ensure every repeating-row <table> has 'S No' as its first column with sequential 1, 2, 3..."""
    import re

    if not html or "<table" not in html.lower():
        return html

    def _process_table(match: re.Match) -> str:
        tbl = match.group(0)
        thead_m = re.search(r"(<thead\b[^>]*>)(.*?)(</thead>)", tbl, re.IGNORECASE | re.DOTALL)
        tbody_m = re.search(r"(<tbody\b[^>]*>)(.*?)(</tbody>)", tbl, re.IGNORECASE | re.DOTALL)
        if not thead_m or not tbody_m:
            return tbl

        thead_inner = thead_m.group(2)
        if re.search(r"\b(s\.?\s*no|sr\.?\s*no|sl\.?\s*no)\b", thead_inner, re.IGNORECASE):
            return tbl

        # Prepend <th>S No</th> to the first <tr> in <thead>
        new_thead_inner = re.sub(
            r"(<tr\b[^>]*>)",
            r'\1<th style="width:36px;text-align:center;">S No</th>',
            thead_inner,
            count=1,
            flags=re.IGNORECASE,
        )

        # Prepend sequential <td>1</td>, <td>2</td>... to non-colspan <tr> rows in <tbody>
        counter = [0]

        def _add_row_sno(row_m: re.Match) -> str:
            row_tag = row_m.group(1)
            row_body = row_m.group(2)
            row_end = row_m.group(3)
            if re.search(r"\bcolspan\s*=", row_body, re.IGNORECASE):
                return row_m.group(0)
            counter[0] += 1
            return f'{row_tag}<td style="text-align:center;">{counter[0]}</td>{row_body}{row_end}'

        new_tbody_inner = re.sub(
            r"(<tr\b[^>]*>)(.*?)(</tr>)",
            _add_row_sno,
            tbody_m.group(2),
            flags=re.IGNORECASE | re.DOTALL,
        )
        tbl = tbl[:thead_m.start(2)] + new_thead_inner + tbl[thead_m.end(2):]
        # Re-locate tbody after thead replacement
        tbody_m2 = re.search(r"(<tbody\b[^>]*>)(.*?)(</tbody>)", tbl, re.IGNORECASE | re.DOTALL)
        if tbody_m2:
            tbl = tbl[:tbody_m2.start(2)] + new_tbody_inner + tbl[tbody_m2.end(2):]
        return tbl

    return re.sub(r"<table\b[^>]*>.*?</table>", _process_table, html, flags=re.IGNORECASE | re.DOTALL)


def _resolve_safe_binding(expr: str, context: dict) -> str:
    """Resolve allowlisted {{ obj.attr }} bindings from context safely."""
    from django.utils.html import escape

    parts = [p.strip() for p in expr.split(".") if p.strip()]
    allowed_roots = {
        "company", "firm", "issuer", "party", "customer",
        "invoice", "order", "quotation", "voucher", "payment", "totals",
        "document_number", "document_date", "currency",
        "total", "subtotal", "discount", "tax", "cgst", "sgst", "igst",
        "notes", "terms",
    }
    if not parts or parts[0] not in allowed_roots:
        return ""
    root = parts[0]
    cur = context.get(root)
    if cur is None and root == "customer":
        cur = context.get("party")
    elif cur is None and root in {"company", "firm", "issuer"}:
        cur = context.get("company") or context.get("issuer") or context.get("firm")
    elif cur is None and root == "totals" and len(parts) == 2:
        cur = context.get(parts[1])
        return "" if cur is None else escape(str(cur))
    elif cur is None and root == "document_number":
        inv = context.get("invoice")
        quo = context.get("quotation")
        ord_obj = context.get("order")
        cur = (
            getattr(inv, "number", None)
            or getattr(quo, "quotation_number", None)
            or (f"ORD-{ord_obj.id}" if ord_obj is not None else None)
        )
    for attr in parts[1:]:
        if attr.startswith("_"):
            return ""
        if cur is None:
            return ""
        if isinstance(cur, dict):
            cur = cur.get(attr)
        else:
            val = getattr(cur, attr, None)
            if (val is None or val == "") and root in {"company", "firm", "issuer"}:
                if attr == "company_name":
                    val = getattr(cur, "business_name", None)
                elif attr == "business_name":
                    val = getattr(cur, "company_name", None)
            cur = val
    if cur is None:
        return ""
    return escape(str(cur))


def _validate_and_render_barcode_svg(value: str, fmt: str) -> tuple[bool, str]:
    """Validate barcode value for the exact format and return (ok, data_uri_or_error)."""
    import base64
    import io
    import re
    import barcode
    from barcode.writer import SVGWriter

    val = (value or "").strip()
    if not val:
        return False, "Empty barcode value"
    fmt_norm = (fmt or "code128").strip().lower().replace("-", "").replace("_", "")

    def _check_mod10(digits: str) -> bool:
        total = 0
        for idx, ch in enumerate(reversed(digits[:-1])):
            total += int(ch) * (3 if idx % 2 == 0 else 1)
        expected = (10 - (total % 10)) % 10
        return int(digits[-1]) == expected

    if fmt_norm == "code128":
        if len(val) > 80 or not all(32 <= ord(c) <= 126 for c in val):
            return False, "Invalid Code 128 input"
        cls_name = "code128"
    elif fmt_norm == "code39":
        if len(val) > 48 or not re.fullmatch(r"[0-9A-Z\-. $/+%]+", val):
            return False, "Invalid Code 39 input"
        cls_name = "code39"
    elif fmt_norm == "ean13":
        if not re.fullmatch(r"\d{12,13}", val):
            return False, "EAN-13 requires 12 or 13 digits"
        if len(val) == 13 and not _check_mod10(val):
            return False, "Invalid EAN-13 check digit"
        cls_name = "ean13"
    elif fmt_norm == "ean8":
        if not re.fullmatch(r"\d{7,8}", val):
            return False, "EAN-8 requires 7 or 8 digits"
        if len(val) == 8 and not _check_mod10(val):
            return False, "Invalid EAN-8 check digit"
        cls_name = "ean8"
    elif fmt_norm == "upca":
        if not re.fullmatch(r"\d{11,12}", val):
            return False, "UPC-A requires 11 or 12 digits"
        if len(val) == 12 and not _check_mod10(val):
            return False, "Invalid UPC-A check digit"
        cls_name = "upca"
    elif fmt_norm == "itf":
        if not re.fullmatch(r"\d{2,40}", val) or len(val) % 2 != 0:
            return False, "ITF requires an even number of digits"
        cls_name = "itf"
    else:
        return False, f"Unsupported barcode format: {fmt}"

    try:
        b_cls = barcode.get_barcode_class(cls_name)
        buf = io.BytesIO()
        b_cls(val, writer=SVGWriter()).write(buf, options={"quiet_zone": 6.5, "module_height": 12.0})
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return True, f"data:image/svg+xml;base64,{b64}"
    except Exception as exc:
        return False, f"Barcode generation failed: {exc}"


def _render_qr_svg(value: str) -> tuple[bool, str]:
    """Validate QR payload and return (ok, data_uri_or_error)."""
    import base64
    import io
    import re
    import qrcode
    import qrcode.image.svg

    val = (value or "").strip()
    if not val:
        return False, "Empty QR payload"
    if len(val) > 1024:
        return False, "QR payload too long"
    low = val.lower()
    if "<script" in low or "javascript:" in low or re.search(r"on\w+\s*=", low):
        return False, "Unsafe QR payload"
    try:
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=6, border=4)
        qr.add_data(val)
        qr.make(fit=True)
        img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
        buf = io.BytesIO()
        img.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return True, f"data:image/svg+xml;base64,{b64}"
    except Exception as exc:
        return False, f"QR generation failed: {exc}"


def build_financial_breakdown(*, order=None, invoice=None, payment=None) -> dict:
    """Canonical Decimal financial breakdown shared across Order, Invoice, Payment, and Voucher."""
    from decimal import Decimal, ROUND_HALF_UP
    q2 = lambda v: Decimal(str(v or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if order is None and invoice is not None:
        order = getattr(invoice, "order", None)
    if invoice is None and payment is not None:
        invoice = getattr(payment, "invoice", None)
        if order is None and invoice is not None:
            order = getattr(invoice, "order", None)
    if order is None and payment is not None:
        order = getattr(payment, "order", None)

    items = list(order.items.all()) if order is not None and hasattr(order, "items") else []
    gross = sum((q2(it.line_total() if callable(getattr(it, "line_total", None)) else getattr(it, "line_total", 0)) for it in items), Decimal("0.00"))
    order_disc = q2(getattr(order, "discount_amount", 0)) if order is not None else Decimal("0.00")
    tax_amt = q2(getattr(order, "tax_amount", 0)) if order is not None else Decimal("0.00")
    taxable = max(Decimal("0.00"), gross - order_disc).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    net = q2(getattr(invoice, "amount", None) if invoice is not None and getattr(invoice, "amount", None) is not None else (order.total_amount() if order is not None and callable(getattr(order, "total_amount", None)) else taxable + tax_amt))
    paid = q2(getattr(payment, "amount", 0)) if payment is not None else (net - q2(getattr(order, "due_amount", 0)) if order is not None else Decimal("0.00"))
    due = max(Decimal("0.00"), net - paid).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "gross_subtotal": gross,
        "item_discount": Decimal("0.00"),
        "order_discount": order_disc,
        "total_discount": order_disc,
        "discount_type": getattr(order, "discount_type", "none") if order is not None else "none",
        "discount_value": q2(getattr(order, "discount_value", 0)) if order is not None else Decimal("0.00"),
        "taxable_amount": taxable,
        "tax_amount": tax_amt,
        "net_payable": net,
        "amount_received": paid,
        "balance_due": due,
    }


def _compile_studio_elements_to_html(elements: list, context: dict) -> str:
    """Safely compile allowlisted studio JSON elements into HTML with real context bindings."""
    import re
    from django.utils.html import escape

    allowed_types = {
        "text", "heading", "header", "footer", "party", "company", "table", "totals",
        "logo", "signature", "notes", "terms", "divider", "qr", "barcode",
    }
    blocks = []
    for el in elements:
        if not isinstance(el, dict):
            continue
        el_type = str(el.get("type") or "text").strip().lower()
        if el_type not in allowed_types:
            continue

        if el_type == "table":
            from decimal import Decimal, ROUND_HALF_UP
            items = context.get("items") or []
            striped = bool(el.get("striped"))
            raw_pad = el.get("rowPadding", 4)
            pad = raw_pad if isinstance(raw_pad, int) and not isinstance(raw_pad, bool) and 2 <= raw_pad <= 20 else 4
            raw_bcol = str(el.get("borderColor") or "#cbd5e1").strip()
            bcol = raw_bcol if re.fullmatch(r"#[0-9a-fA-F]{3,6}", raw_bcol) else "#cbd5e1"
            cell_style = f"padding:{pad}px;border-bottom:1px solid {bcol};text-align:left;"
            raw_cols = el.get("columns")
            cols = [str(c).strip() for c in raw_cols if str(c).strip()] if isinstance(raw_cols, list) and raw_cols else ["Item", "Qty", "Rate", "Amount"]
            rows_html = []
            for idx, it in enumerate(items):
                name = escape(str(getattr(getattr(it, "product", None), "name", None) or getattr(it, "name", "") or "Item"))
                hsn = escape(str(getattr(getattr(it, "product", None), "hsn_code", None) or "-"))
                qty = escape(str(getattr(it, "qty", getattr(it, "quantity", 1)) or 1))
                rate = escape(str(getattr(it, "price", getattr(it, "rate", "0.00")) or "0.00"))
                disc = escape(str(getattr(it, "discount_amount", getattr(it, "discount", "0.00")) or "0.00"))
                lt_raw = it.line_total() if callable(getattr(it, "line_total", None)) else getattr(it, "line_total", None)
                if lt_raw is None:
                    lt_raw = getattr(it, "total", getattr(it, "amount", ""))
                tp = getattr(it, "tax_percent", None)
                if tp is None and getattr(it, "product", None) is not None:
                    tp = getattr(it.product, "gst_rate", Decimal("0.00"))
                tax_pct = Decimal(str(tp or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                lt_dec = Decimal(str(lt_raw or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if lt_raw != "" else Decimal("0.00")
                tax_amt = (lt_dec * tax_pct / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                tax_disp = escape(f"{tax_amt:.2f} ({tax_pct:.2f}%)" if tax_pct > 0 else "0.00")
                amt = escape(str(getattr(it, "total", getattr(it, "amount", "")) or (lt_dec + tax_amt if lt_raw != "" else "")))
                col_map = {
                    "item": name, "product": name, "description": name,
                    "hsn": hsn, "hsn/sac": hsn,
                    "qty": qty, "quantity": qty,
                    "rate": rate, "price": rate, "unit price": rate,
                    "discount": disc, "disc": disc,
                    "tax": tax_disp, "gst": tax_disp,
                    "amount": amt, "total": amt, "line total": amt,
                }
                tds = "".join(f'<td style="{cell_style}">{col_map.get(c.lower(), "")}</td>' for c in cols)
                bg_style = ' style="background:#f8fafc;"' if (striped and idx % 2 == 1) else ""
                rows_html.append(f"<tr{bg_style}>{tds}</tr>")
            ths = "".join(f'<th style="{cell_style}">{escape(c)}</th>' for c in cols)
            tbody = "".join(rows_html) if rows_html else f'<tr><td colspan="{len(cols)}">No items</td></tr>'
            blocks.append(
                "<table repeat=\"1\" style=\"width:100%;border-collapse:collapse;margin:8px 0;\">"
                f"<thead><tr>{ths}</tr></thead>"
                f"<tbody>{tbody}</tbody></table>"
            )
            continue

        if el_type in {"barcode", "qr"}:
            binding_path = str(el.get("binding") or "").strip()
            if binding_path:
                resolved_val = _resolve_safe_binding(binding_path, context)
            else:
                raw_t = str(el.get("text") or "")
                resolved_val = re.sub(r"\{\{\s*([a-zA-Z0-9_.]+)\s*\}\}", lambda m: _resolve_safe_binding(m.group(1), context), raw_t)
            raw_align = str(el.get("align") or "left").strip().lower()
            align = raw_align if raw_align in {"left", "center", "right"} else "left"
            if el_type == "barcode":
                fmt = str(el.get("format") or "code128").strip().lower()
                ok, payload = _validate_and_render_barcode_svg(resolved_val, fmt)
                if ok:
                    blocks.append(f'<div style="text-align:{align};margin:6px 0;"><img src="{payload}" alt="Barcode ({escape(fmt)})" style="max-height:72px;" /></div>')
                else:
                    blocks.append(f'<div class="studio-barcode-unavailable" style="text-align:{align};color:#b91c1c;font-size:11px;margin:4px 0;">{escape(payload)}</div>')
            else:
                ok, payload = _render_qr_svg(resolved_val)
                if ok:
                    size = el.get("size", 96)
                    sz = size if isinstance(size, int) and not isinstance(size, bool) and 48 <= size <= 240 else 96
                    blocks.append(f'<div style="text-align:{align};margin:6px 0;"><img src="{payload}" alt="QR Code" style="width:{sz}px;height:{sz}px;" /></div>')
                else:
                    blocks.append(f'<div class="studio-qr-unavailable" style="text-align:{align};color:#b91c1c;font-size:11px;margin:4px 0;">{escape(payload)}</div>')
            continue

        raw_text = str(el.get("text") or "")
        low = raw_text.lower()
        if "<script" in low or "javascript:" in low or re.search(r"on\w+\s*=", low):
            continue

        def _repl(m: re.Match) -> str:
            return _resolve_safe_binding(m.group(1), context)

        escaped_text = escape(raw_text)
        bound_text = re.sub(r"\{\{\s*([a-zA-Z0-9_.]+)\s*\}\}", _repl, escaped_text)
        if el_type in {"totals", "summary"}:
            from decimal import Decimal, ROUND_HALF_UP
            disc_val = Decimal(str(context.get("discount_amount") or context.get("discount") or 0))
            if disc_val > 0 and "Discount:" not in bound_text:
                sub_val = Decimal(str(context.get("subtotal") or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                disc_fmt = disc_val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                bound_text = f"Gross Subtotal: {sub_val} | Discount: -{disc_fmt}<br/>" + bound_text

        raw_fs = el.get("fontSize", 12)
        fs = raw_fs if isinstance(raw_fs, int) and not isinstance(raw_fs, bool) and 8 <= raw_fs <= 72 else 12
        raw_color = str(el.get("color") or "#0f172a").strip()
        color = raw_color if re.fullmatch(r"#[0-9a-fA-F]{3,6}", raw_color) else "#0f172a"
        raw_align = str(el.get("align") or "left").strip().lower()
        align = raw_align if raw_align in {"left", "center", "right"} else "left"
        raw_mb = el.get("marginBottom", 4)
        mb = raw_mb if isinstance(raw_mb, int) and not isinstance(raw_mb, bool) and 0 <= raw_mb <= 48 else 4
        raw_pad = el.get("padding", 0)
        pad = raw_pad if isinstance(raw_pad, int) and not isinstance(raw_pad, bool) and 0 <= raw_pad <= 24 else 0

        blocks.append(
            f'<div style="font-size:{fs}px;color:{color};text-align:{align};margin:4px 0 {mb}px 0;padding:{pad}px;">{bound_text}</div>'
        )

    return '<div class="studio-compiled-doc">' + "".join(blocks) + "</div>"


class DocumentTemplateRenderer:
    """Render HTML for a resolved PrintTemplate, with category & XSS checks and safe fallback."""

    @staticmethod
    def render(*, template_obj: Optional[PrintTemplate], fallback_template: str, context: dict) -> str:
        import logging
        logger = logging.getLogger(__name__)
        req_cat = context.get("document_category")
        if template_obj:
            if req_cat and template_obj.document_type != req_cat:
                logger.warning("Template category mismatch: expected %s, got %s", req_cat, template_obj.document_type)
            else:
                if getattr(template_obj, "design_project_id", None):
                    from printer_config.canvas_adapter import CanvasToPrintAdapter
                    canvas_html, _ = CanvasToPrintAdapter(template_obj).render_html(context)
                    return canvas_html
                json_cfg = getattr(template_obj, "json_config", None)
                if isinstance(json_cfg, dict) and isinstance(json_cfg.get("elements"), list) and json_cfg.get("elements"):
                    compiled_html = _compile_studio_elements_to_html(json_cfg["elements"], context)
                    return _inject_serial_number_column(compiled_html)
                html_src = getattr(template_obj, "html_template", "") or ""
                if html_src:
                    if "<script" in html_src.lower() or "javascript:" in html_src.lower():
                        logger.warning("Unsafe script blocked in template id=%s", getattr(template_obj, "id", None))
                    else:
                        try:
                            import re
                            from django.template import Context, Template
                            if "Sample Item" in html_src and context.get("items"):
                                from decimal import Decimal, ROUND_HALF_UP
                                class _ItemPrintProxy:
                                    def __init__(self, item):
                                        self._item = item
                                        self.product = getattr(item, "product", None)
                                        self.raw_name = getattr(item, "raw_name", "")
                                        self.description = getattr(item, "description", "")
                                        self.qty = getattr(item, "qty", getattr(item, "dispatched_qty", 1))
                                        self.dispatched_qty = getattr(item, "dispatched_qty", self.qty)
                                        self.price = getattr(item, "price", Decimal("0.00"))
                                        lt = item.line_total() if callable(getattr(item, "line_total", None)) else getattr(item, "line_total", None)
                                        if lt is None:
                                            lt = Decimal(str(self.qty or 0)) * Decimal(str(self.price or 0))
                                        self.line_total = Decimal(str(lt)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                                        tp = getattr(item, "tax_percent", None)
                                        if tp is None and self.product is not None:
                                            tp = getattr(self.product, "gst_rate", Decimal("0.00"))
                                        self.tax_percent = Decimal(str(tp or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                                        self.tax_amount = (self.line_total * self.tax_percent / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                                        self.tax_display = f"{self.tax_amount:.2f} ({self.tax_percent:.2f}%)" if self.tax_percent > 0 else "0.00"
                                        self.total_with_tax = (self.line_total + self.tax_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                                        self.total = self.total_with_tax
                                    def __getattr__(self, name):
                                        return getattr(self._item, name)

                                ctx_copy = dict(context)
                                ctx_copy["items"] = [_ItemPrintProxy(it) for it in context["items"]]
                                has_tax_col = bool(re.search(r"<th[^>]*>\s*Tax\s*</th>", html_src, flags=re.IGNORECASE))
                                if has_tax_col:
                                    dyn_rows = (
                                        "{% for it in items %}<tr>"
                                        "<td>{% firstof it.product.name it.raw_name it.description 'Item' %}</td>"
                                        "<td>{% firstof it.product.hsn_code '-' %}</td>"
                                        "<td>{% firstof it.qty it.dispatched_qty 1 %}</td>"
                                        "<td>{% firstof it.price '0.00' %}</td>"
                                        "<td>{{ it.tax_display }}</td>"
                                        "<td>{{ it.total_with_tax }}</td>"
                                        "</tr>{% endfor %}"
                                    )
                                else:
                                    dyn_rows = (
                                        "{% for it in items %}<tr>"
                                        "<td>{% firstof it.product.name it.raw_name it.description 'Item' %}</td>"
                                        "<td>{% firstof it.product.hsn_code '-' %}</td>"
                                        "<td>{% firstof it.qty it.dispatched_qty 1 %}</td>"
                                        "<td>{% firstof it.price '0.00' %}</td>"
                                        "<td>{{ it.total_with_tax }}{% if it.tax_percent > 0 %} <span style='font-size:10px;color:#475569;'>(Tax: {{ it.tax_display }})</span>{% endif %}</td>"
                                        "</tr>{% endfor %}"
                                    )
                                html_src = re.sub(r"<tr>\s*<td>\s*Sample Item\s*</td>.*?</tr>", dyn_rows, html_src, flags=re.IGNORECASE | re.DOTALL)
                                disc_val = Decimal(str(ctx_copy.get("discount_amount") or ctx_copy.get("discount") or 0))
                                if disc_val > 0 and "Discount:" not in html_src:
                                    sub_val = Decimal(str(ctx_copy.get("subtotal") or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                                    disc_fmt = disc_val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                                    summary_html = (
                                        f"<div style='text-align:right;font-size:12px;color:#334155;margin-top:8px;'>"
                                        f"Gross Subtotal: {sub_val} | Discount: -{disc_fmt}"
                                        f"</div>"
                                    )
                                    html_src = re.sub(r"(<div[^>]*>\s*Total:)", summary_html + r"\1", html_src, count=1, flags=re.IGNORECASE)
                                return _inject_serial_number_column(Template(html_src).render(Context(ctx_copy)))
                            return _inject_serial_number_column(Template(html_src).render(Context(context)))
                        except Exception:
                            logger.exception("Template render failed for id=%s; using fallback", getattr(template_obj, "id", None))
        if req_cat and req_cat != PrintDocumentType.INVOICE and fallback_template == "commerce/invoice_print.html":
            from django.utils.html import escape
            safe_cat = escape(str(req_cat))
            return f"<div class=\"doc-category-fallback\" data-category=\"{safe_cat}\">Document ({safe_cat})</div>"
        render_ctx = dict(context)
        comp = render_ctx.get("company") or render_ctx.get("issuer") or render_ctx.get("firm")
        if comp is None:
            render_ctx["company"] = {"company_name": ""}
        elif not isinstance(comp, dict) and not hasattr(comp, "company_name"):
            class _CompanyFallbackProxy:
                def __init__(self, obj):
                    self._obj = obj
                def __getattr__(self, name):
                    if name == "company_name":
                        return getattr(self._obj, "business_name", "") or ""
                    return getattr(self._obj, name)
            render_ctx["company"] = _CompanyFallbackProxy(comp)
        elif "company" not in render_ctx:
            render_ctx["company"] = comp
        return _inject_serial_number_column(render_to_string(fallback_template, render_ctx))


def validate_document_completeness(doc, items_count=0, company_ctx=None, require_items=False):
    missing = []
    if doc is None:
        missing.append("document")
    if doc is not None and not getattr(doc, "party_id", None):
        missing.append("party")
    if require_items and int(items_count or 0) <= 0:
        missing.append("items")
    cname = (company_ctx or {}).get("company_name") if isinstance(company_ctx, dict) else getattr(company_ctx, "company_name", "")
    if not (cname or "").strip():
        missing.append("company_name")
    return {
        "valid": len(missing) == 0,
        "expected_items": int(items_count or 0),
        "missing_fields": missing,
        "company_resolved": bool((cname or "").strip()),
    }
