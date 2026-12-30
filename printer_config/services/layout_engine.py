"""Standardized, validated JSON layout schema and safe CSS generator for Billentra Document Design Studio."""

import re
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, ValidationError
from django.utils.html import format_html
from django.utils.safestring import mark_safe

SCHEMA_VERSION = 1

ALLOWED_ELEMENT_TYPES = {
    "heading", "header", "text", "paragraph", "logo", "company", "party", "meta", "table",
    "tax", "totals", "payment", "bank", "qr", "barcode", "signature",
    "stamp", "declaration", "notes", "terms", "divider", "footer", "pagenum",
}
ALLOWED_ALIGNS = {"left", "center", "right"}
ALLOWED_FONT_WEIGHTS = {"400", "500", "600", "700", "normal", "bold"}
ALLOWED_PAPER_SIZES = {"a4", "a5", "a3", "letter", "legal", "pos_80", "pos_58", "80mm", "58mm"}
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

THEME_PRESETS = [
    # A. Invoice Templates (5)
    {"slug": "billentra-corporate", "name": "Billentra Corporate", "category": "invoice", "family": "Corporate", "layout_mode": "split_header", "header_style": "two-col-meta", "table_density": "standard", "totals_position": "right-box", "accent": "#1e3a8a", "fontSize": 22},
    {"slug": "modern-gst-invoice", "name": "Modern GST Invoice", "category": "invoice", "family": "GST Professional", "layout_mode": "boxed_gst", "header_style": "gst-grid", "table_density": "detailed-hsn", "totals_position": "tax-split-right", "accent": "#1d4ed8", "fontSize": 20},
    {"slug": "premium-business-invoice", "name": "Premium Business Invoice", "category": "invoice", "family": "Premium", "layout_mode": "executive_banner", "header_style": "full-banner", "table_density": "relaxed", "totals_position": "bottom-summary", "accent": "#0f766e", "fontSize": 24},
    {"slug": "minimal-clean-invoice", "name": "Minimal Clean Invoice", "category": "invoice", "family": "Minimal", "layout_mode": "compact_strip", "header_style": "minimal-line", "table_density": "airy", "totals_position": "inline-right", "accent": "#0f172a", "fontSize": 20},
    {"slug": "professional-tax-invoice", "name": "Professional Tax Invoice", "category": "invoice", "family": "Classic", "layout_mode": "detailed_grid", "header_style": "bordered-classic", "table_density": "compact", "totals_position": "boxed-footer", "accent": "#334155", "fontSize": 19},
    # B. Receipt Templates (5)
    {"slug": "corporate-payment-receipt", "name": "Corporate Payment Receipt", "category": "receipt", "family": "Corporate", "layout_mode": "classic_voucher", "header_style": "voucher-top", "table_density": "standard", "totals_position": "amount-highlight", "accent": "#1e40af", "fontSize": 18},
    {"slug": "modern-cash-receipt", "name": "Modern Cash Receipt", "category": "receipt", "family": "Modern", "layout_mode": "modern_card", "header_style": "card-badge", "table_density": "relaxed", "totals_position": "pill-total", "accent": "#047857", "fontSize": 18},
    {"slug": "bank-upi-payment-receipt", "name": "Bank/UPI Payment Receipt", "category": "receipt", "family": "Digital", "layout_mode": "ack_letter", "header_style": "upi-ref-bar", "table_density": "standard", "totals_position": "utr-summary", "accent": "#0369a1", "fontSize": 18},
    {"slug": "customer-collection-receipt", "name": "Customer Collection Receipt", "category": "receipt", "family": "Retail", "layout_mode": "counter_slip", "header_style": "narrow-strip", "table_density": "compact", "totals_position": "bottom-line", "accent": "#b45309", "fontSize": 16},
    {"slug": "professional-ledger-receipt", "name": "Professional Ledger Receipt", "category": "receipt", "family": "Classic", "layout_mode": "detailed_grid", "header_style": "ledger-ref", "table_density": "standard", "totals_position": "balance-box", "accent": "#374151", "fontSize": 18},
    # C. Accounting Templates (6)
    {"slug": "party-ledger-statement", "name": "Party Ledger Statement", "category": "report_layout", "family": "Accounting", "layout_mode": "ledger_table", "header_style": "period-bar", "table_density": "compact", "totals_position": "closing-balance", "accent": "#0369a1", "fontSize": 18},
    {"slug": "cash-book", "name": "Cash Book", "category": "report_layout", "family": "Accounting", "layout_mode": "cashbook_dual", "header_style": "dual-col-book", "table_density": "compact", "totals_position": "daily-closing", "accent": "#0f766e", "fontSize": 18},
    {"slug": "bank-book", "name": "Bank Book", "category": "report_layout", "family": "Accounting", "layout_mode": "bankbook_dual", "header_style": "bank-recon-bar", "table_density": "compact", "totals_position": "bank-closing", "accent": "#1d4ed8", "fontSize": 18},
    {"slug": "trial-balance", "name": "Trial Balance", "category": "report_layout", "family": "Accounting", "layout_mode": "journal_dr_cr", "header_style": "as-on-date", "table_density": "dense", "totals_position": "dr-cr-parity", "accent": "#334155", "fontSize": 18},
    {"slug": "profit-loss-statement", "name": "Profit & Loss Statement", "category": "report_layout", "family": "Accounting", "layout_mode": "statement_summary", "header_style": "fy-header", "table_density": "standard", "totals_position": "net-profit-row", "accent": "#6d28d9", "fontSize": 18},
    {"slug": "balance-sheet", "name": "Balance Sheet", "category": "report_layout", "family": "Accounting", "layout_mode": "expense_voucher", "header_style": "liabilities-assets", "table_density": "standard", "totals_position": "t-account-total", "accent": "#1e3a8a", "fontSize": 18},
    # D. Business Operations (4)
    {"slug": "purchase-order", "name": "Purchase Order", "category": "purchase_bill", "family": "Procurement", "layout_mode": "po_procurement", "header_style": "supplier-ship-to", "table_density": "standard", "totals_position": "po-terms-right", "accent": "#374151", "fontSize": 19},
    {"slug": "sales-order", "name": "Sales Order", "category": "order_slip", "family": "Commerce", "layout_mode": "split_header", "header_style": "order-dispatch", "table_density": "standard", "totals_position": "right-box", "accent": "#0284c7", "fontSize": 19},
    {"slug": "delivery-challan", "name": "Delivery Challan", "category": "delivery_challan", "family": "Logistics", "layout_mode": "challan_logistics", "header_style": "transport-meta", "table_density": "compact", "totals_position": "qty-only-footer", "accent": "#b45309", "fontSize": 18},
    {"slug": "quotation-estimate", "name": "Quotation / Estimate", "category": "voucher", "family": "Sales", "layout_mode": "credit_note_adj", "header_style": "validity-banner", "table_density": "relaxed", "totals_position": "estimate-total", "accent": "#7c3aed", "fontSize": 20},
]


def _safe_int(val, default, min_val, max_val):
    try:
        iv = int(val)
    except (TypeError, ValueError):
        return default
    return max(min_val, min(max_val, iv))


def _safe_hex(val, default):
    if isinstance(val, str) and HEX_COLOR_RE.match(val.strip()):
        return val.strip()
    return default


class StudioElementSchema(BaseModel):
    id: str = Field(default="el_0", max_length=40)
    type: str
    x: int = Field(default=0, ge=0, le=2000)
    y: int = Field(default=0, ge=0, le=3000)
    w: int = Field(default=200, ge=20, le=2000)
    h: int = Field(default=40, ge=16, le=2000)
    fontSize: int = Field(default=12, ge=8, le=72)
    fontWeight: str = "400"
    borderRadius: int = Field(default=0, ge=0, le=32)
    padding: int = Field(default=4, ge=0, le=48)
    align: str = "left"
    color: str = "#0f172a"
    bg: str = "#ffffff"
    z: int = Field(default=1, ge=1, le=100)
    locked: bool = False
    visible: bool = True
    text: str = Field(default="", max_length=500)


class StudioLayoutSchema(BaseModel):
    schema_version: int = SCHEMA_VERSION
    paper_size: str = "a4"
    is_landscape: bool = False
    elements: List[StudioElementSchema] = Field(default_factory=list)


def validate_layout_payload(payload):
    """Validate incoming Studio JSON layout. Returns (cleaned_dict, error_message_or_None)."""
    if not isinstance(payload, dict):
        return None, "Payload must be a JSON object."

    paper_size = str(payload.get("paper_size") or "a4").strip().lower()
    if paper_size not in ALLOWED_PAPER_SIZES:
        return None, f"Unsupported paper_size: {paper_size}"

    raw_elements = payload.get("elements")
    if not isinstance(raw_elements, list):
        return None, "elements must be a list."

    cleaned_elements = []
    for idx, el in enumerate(raw_elements):
        if not isinstance(el, dict):
            return None, f"Element at index {idx} must be an object."
        el_type = str(el.get("type") or "").strip().lower()
        if el_type not in ALLOWED_ELEMENT_TYPES:
            return None, f"Unsupported element type: {el_type}"

        align = str(el.get("align") or "left").strip().lower()
        if align not in ALLOWED_ALIGNS:
            align = "left"
        font_weight = str(el.get("fontWeight") or "400").strip().lower()
        if font_weight not in ALLOWED_FONT_WEIGHTS:
            font_weight = "400"

        cleaned_elements.append({
            "id": str(el.get("id") or f"el_{idx}")[:40],
            "type": el_type,
            "x": _safe_int(el.get("x"), 0, 0, 2000),
            "y": _safe_int(el.get("y"), 0, 0, 3000),
            "w": _safe_int(el.get("w"), 200, 20, 2000),
            "h": _safe_int(el.get("h"), 40, 16, 2000),
            "fontSize": _safe_int(el.get("fontSize"), 12, 8, 72),
            "fontWeight": font_weight,
            "borderRadius": _safe_int(el.get("borderRadius"), 0, 0, 32),
            "padding": _safe_int(el.get("padding"), 4, 0, 48),
            "align": align,
            "color": _safe_hex(el.get("color"), "#0f172a"),
            "bg": _safe_hex(el.get("bg"), "#ffffff"),
            "z": _safe_int(el.get("z"), idx + 1, 1, 100),
            "locked": bool(el.get("locked", False)),
            "visible": bool(el.get("visible", True)),
            "text": str(el.get("text") or "")[:500],
        })

    return {
        "schema_version": SCHEMA_VERSION,
        "paper_size": paper_size,
        "is_landscape": bool(payload.get("is_landscape", False)),
        "elements": cleaned_elements,
    }, None


TABLE_DENSITY_CSS = {
    "compact": "table th, table td { padding: 3px 6px !important; font-size: 11px !important; line-height: 1.2 !important; }",
    "dense": "table th, table td { padding: 2px 5px !important; font-size: 10.5px !important; line-height: 1.15 !important; }",
    "detailed-hsn": "table th, table td { padding: 4px 7px !important; font-size: 11px !important; line-height: 1.25 !important; }",
    "standard": "table th, table td { padding: 6px 10px !important; font-size: 12px !important; line-height: 1.4 !important; }",
    "relaxed": "table th, table td { padding: 10px 14px !important; font-size: 13px !important; line-height: 1.6 !important; }",
    "airy": "table th, table td { padding: 12px 16px !important; font-size: 13px !important; line-height: 1.7 !important; }",
}

TOTALS_POSITION_CSS = {
    "right-box": ".invoice-print-totals { margin-left: auto !important; text-align: right !important; max-width: 340px; }",
    "tax-split-right": ".invoice-print-totals { margin-left: auto !important; text-align: right !important; border-left: 3px solid #1d4ed8; padding-left: 12px; }",
    "inline-right": ".invoice-print-totals { margin-left: auto !important; text-align: right !important; }",
    "bottom-summary": ".invoice-print-totals { width: 100% !important; border-top: 2px solid #cbd5e1; padding-top: 10px; }",
    "boxed-footer": ".invoice-print-totals { width: 100% !important; border: 1px solid #334155; padding: 10px; }",
}

HEADER_STYLE_CSS = {
    "full-banner": ".invoice-print-header { background: #0f172a !important; color: #ffffff !important; padding: 14px !important; border-radius: 6px; }",
    "two-col-meta": ".invoice-print-header { display: flex !important; justify-content: space-between !important; }",
    "bordered-classic": ".invoice-print-header { border: 1px solid #334155 !important; padding: 10px !important; }",
    "minimal-line": ".invoice-print-header { border-bottom: 1px solid #e2e8f0 !important; padding-bottom: 8px !important; }",
}


def render_layout_css(json_config, template_id=""):
    """Generate a safe <style> block from validated json_config.elements and layout metadata."""
    if not isinstance(json_config, dict):
        return ""
    elements = json_config.get("elements")
    if not isinstance(elements, list):
        elements = []

    rules = []
    td = str(json_config.get("table_density") or "").strip().lower()
    if td in TABLE_DENSITY_CSS:
        rules.append(TABLE_DENSITY_CSS[td])
    tp = str(json_config.get("totals_position") or "").strip().lower()
    if tp in TOTALS_POSITION_CSS:
        rules.append(TOTALS_POSITION_CSS[tp])
    hs = str(json_config.get("header_style") or "").strip().lower()
    if hs in HEADER_STYLE_CSS:
        rules.append(HEADER_STYLE_CSS[hs])
    for el in elements:
        if not isinstance(el, dict):
            continue
        el_type = str(el.get("type") or "").strip().lower()
        if el_type not in ALLOWED_ELEMENT_TYPES:
            continue
        font_size = _safe_int(el.get("fontSize"), 12, 8, 72)
        color = _safe_hex(el.get("color"), "#0f172a")
        align = str(el.get("align") or "left").strip().lower()
        if align not in ALLOWED_ALIGNS:
            align = "left"
        display = "none" if el.get("visible") is False else "block"
        rules.append(
            f".studio-el-{el_type}, .invoice-print-{el_type} "
            f"{{ font-size: {font_size}px !important; color: {color} !important; "
            f"text-align: {align} !important; display: {display}; }}"
        )

    if not rules:
        return ""
    return format_html(
        '<style data-studio-template="{}">{}</style>',
        str(template_id),
        mark_safe("\n".join(rules)),
    )


PAPER_DIMENSIONS_MM = {
    "a4": (210.0, 297.0),
    "a5": (148.0, 210.0),
    "a3": (297.0, 420.0),
    "letter": (215.9, 279.4),
    "legal": (215.9, 355.6),
    "thermal_58": (58.0, 200.0),
    "pos_58": (58.0, 200.0),
    "58mm": (58.0, 200.0),
    "thermal_80": (80.0, 220.0),
    "pos_80": (80.0, 220.0),
    "80mm": (80.0, 220.0),
}


def resolve_page_dimensions_mm(paper_size="a4", is_landscape=False, custom_w_mm=None, custom_h_mm=None):
    """Resolve physical (width_mm, height_mm) for standard, thermal, or custom paper sizes."""
    ps = str(paper_size or "a4").strip().lower()
    if ps == "custom" and custom_w_mm and custom_h_mm:
        w = max(30.0, min(1000.0, float(custom_w_mm)))
        h = max(30.0, min(1500.0, float(custom_h_mm)))
    else:
        w, h = PAPER_DIMENSIONS_MM.get(ps, (210.0, 297.0))
    if is_landscape and ps not in {"thermal_58", "pos_58", "58mm", "thermal_80", "pos_80", "80mm"}:
        return (h, w)
    return (w, h)


def render_pdf_page_css(paper_size="a4", is_landscape=False, footer_id=None):
    """Return @page CSS rule for xhtml2pdf matching the resolved physical paper size."""
    w, h = resolve_page_dimensions_mm(paper_size, is_landscape=is_landscape)
    ps = str(paper_size or "a4").strip().lower()
    is_thermal = ps in {"thermal_58", "pos_58", "58mm", "thermal_80", "pos_80", "80mm"}
    margin = "3mm" if is_thermal else "12mm"
    if footer_id and not is_thermal:
        content_w = max(20.0, w - 24.0)
        return format_html(
            "<style>@page {{ size: {}mm {}mm; margin: 12mm 12mm 22mm 12mm; "
            "@frame footer_frame {{ -pdf-frame-content: {}; left: 12mm; width: {}mm; bottom: 6mm; height: 14mm; }} "
            "}}</style>",
            w, h, footer_id, content_w,
        )
    return format_html(
        "<style>@page {{ size: {}mm {}mm; margin: {}; }}</style>",
        w, h, margin,
    )


SUPPORTED_CHANNELS = {"office", "pos", "selfcheckout", "ecommerce", "b2b", "b2c"}

CHANNEL_DEFAULT_PROFILES = {
    ("office", "invoice"): {"paper_size": "a4", "layout_mode": "boxed_gst", "output_format": "pdf"},
    ("office", "receipt"): {"paper_size": "a5", "layout_mode": "classic_voucher", "output_format": "pdf"},
    ("pos", "receipt"): {"paper_size": "thermal_80", "layout_mode": "counter_slip", "output_format": "thermal"},
    ("selfcheckout", "receipt"): {"paper_size": "thermal_58", "layout_mode": "counter_slip", "output_format": "html"},
    ("ecommerce", "invoice"): {"paper_size": "a4", "layout_mode": "executive_banner", "output_format": "pdf"},
}


def resolve_output_profile(document_category="invoice", channel="office", resolved_template=None, printer_config=None):
    """Deterministic multi-channel & multi-device output profile resolver."""
    ch = str(channel or "office").strip().lower()
    if ch not in SUPPORTED_CHANNELS:
        ch = "office"
    cat = str(document_category or "invoice").strip().lower()

    default_prof = CHANNEL_DEFAULT_PROFILES.get((ch, cat), {"paper_size": "a4", "layout_mode": "split_header", "output_format": "pdf"})
    paper_size = default_prof["paper_size"]
    source = "channel_default"

    # Never let A4 office config override POS or SelfCheckout thermal channels
    is_thermal_channel = ch in {"pos", "selfcheckout"}
    if resolved_template and isinstance(getattr(resolved_template, "json_config", None), dict):
        jcfg = resolved_template.json_config
        tpl_ps = str(jcfg.get("paper_size") or "").strip().lower()
        if tpl_ps and (not is_thermal_channel or tpl_ps in {"thermal_58", "pos_58", "thermal_80", "pos_80"}):
            paper_size = tpl_ps
            source = "user_template"
    elif printer_config and not is_thermal_channel:
        paper_size = printer_config.printer_type or paper_size
        source = "printer_config"

    dims = resolve_page_dimensions_mm(paper_size)
    return {
        "channel": ch,
        "document_category": cat,
        "paper_size": paper_size,
        "dimensions_mm": dims,
        "output_format": default_prof["output_format"],
        "resolution_source": source,
        "template_id": getattr(resolved_template, "id", None),
    }


def route_device_output(document_category="invoice", channel="office", resolved_template=None, printer_config=None):
    """Route a document to its channel-appropriate device/output target without thermal-to-A4 fallback."""
    profile = resolve_output_profile(
        document_category=document_category,
        channel=channel,
        resolved_template=resolved_template,
        printer_config=printer_config,
    )
    ch = profile["channel"]
    target_map = {
        "office": "office_pdf_or_print",
        "pos": "pos_thermal_escpos",
        "selfcheckout": "selfcheckout_kiosk_html",
        "ecommerce": "ecommerce_digital_pdf",
    }
    mismatch = bool(
        ch in {"pos", "selfcheckout"}
        and printer_config is not None
        and getattr(printer_config, "printer_type", "") == "a4"
    )
    return {
        **profile,
        "route_target": target_map.get(ch, "office_pdf_or_print"),
        "printer_configured": printer_config is not None,
        "printer_mismatch_rejected": mismatch,
        "hardware_status": "NOT TESTED",
    }


def render_layout_mode_dom(layout_mode, title="", subtitle=""):
    """Return a category-aware HTML DOM structural block for the given layout_mode."""
    mode = str(layout_mode or "split_header").strip().lower()
    if mode == "executive_banner":
        return format_html(
            '<header class="billentra-dom-banner" data-layout-mode="executive_banner" '
            'style="background:#0f172a;color:#fff;padding:16px;border-radius:6px;margin-bottom:12px;">'
            '<div class="fw-bold fs-4">{}</div><div class="small opacity-75">{}</div></header>',
            title, subtitle,
        )
    if mode == "boxed_gst":
        return format_html(
            '<section class="billentra-dom-gst-box" data-layout-mode="boxed_gst" '
            'style="border:2px solid #1d4ed8;padding:10px;margin-bottom:12px;display:grid;grid-template-columns:1fr 1fr;gap:8px;">'
            '<div class="fw-bold">{}</div><div class="text-end small">{}</div></section>',
            title, subtitle,
        )
    if mode == "compact_strip":
        return format_html(
            '<div class="billentra-dom-strip" data-layout-mode="compact_strip" '
            'style="border-bottom:1px solid #cbd5e1;padding:6px 0;margin-bottom:8px;display:flex;justify-content:space-between;">'
            '<span class="fw-semibold">{}</span><span class="text-muted small">{}</span></div>',
            title, subtitle,
        )
    return format_html(
        '<div class="billentra-dom-split" data-layout-mode="{}" '
        'style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:12px;">'
        '<div class="fw-bold">{}</div><div class="text-muted small">{}</div></div>',
        mode, title, subtitle,
    )
