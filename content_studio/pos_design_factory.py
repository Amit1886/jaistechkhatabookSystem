"""POS Design & Template Factory (10 categories x 2 variants = 20 templates)."""

from __future__ import annotations

from typing import Any


def _el(
    el_id: str,
    element_type: str,
    x: int,
    y: int,
    width: int,
    height: int,
    z_index: int,
    content: str = "",
    style: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "id": el_id,
        "element_type": element_type,
        "x": x,
        "y": y,
        "width": width,
        "height": height,
        "z_index": z_index,
        "content": content,
        "style": style or {},
    }


def _scene(width: int, height: int, bg: str, elements: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "project": {"width": width, "height": height, "background_color": bg},
        "elements": elements,
    }


def _thermal_receipt_elements(width: int, accent: str, label: str) -> list[dict[str, Any]]:
    pad = 12
    inner = width - pad * 2
    return [
        _el("hdr_bg", "shape", 0, 0, width, 68, 1, style={"background_color": accent}),
        _el("co_name", "text", pad, 12, inner, 24, 2, "{{company.name}}", {"font_size": 15, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"}),
        _el("co_gst", "text", pad, 38, inner, 18, 2, "GSTIN: {{company.gstin}}", {"font_size": 10, "color": "#E2E8F0", "text_align": "center"}),
        _el("doc_title", "text", pad, 78, inner, 22, 2, label, {"font_size": 13, "font_weight": "700", "color": "#0F172A", "text_align": "center"}),
        _el("inv_meta", "text", pad, 104, inner, 34, 2, "No: {{document.number}} | {{document.date}}\nCashier: {{cashier.name}}", {"font_size": 10, "color": "#334155"}),
        _el("cust_meta", "text", pad, 144, inner, 22, 2, "Customer: {{customer.name}}", {"font_size": 10, "color": "#334155"}),
        _el("div1", "shape", pad, 172, inner, 2, 2, style={"background_color": "#CBD5E1"}),
        _el("items_hdr", "text", pad, 180, inner, 20, 2, "Item          Qty   Rate    Amt", {"font_size": 10, "font_weight": "700", "color": "#0F172A"}),
        _el("items_body", "text", pad, 204, inner, 180, 2, "{{items_table}}", {"font_size": 10, "color": "#1E293B"}),
        _el("div2", "shape", pad, 392, inner, 2, 2, style={"background_color": "#CBD5E1"}),
        _el("totals_blk", "text", pad, 402, inner, 110, 2, "Subtotal: {{totals.subtotal}}\nDiscount: {{totals.discount}}\nTax: {{totals.tax}}\nGrand Total: {{totals.grand_total}}\nPaid: {{totals.paid}} | Bal: {{totals.balance}}", {"font_size": 11, "font_weight": "700", "color": "#0F172A"}),
        _el("pay_mode", "text", pad, 520, inner, 22, 2, "Payment: {{payment.method}}", {"font_size": 10, "color": "#334155"}),
        _el("qr", "qr", (width - 96) // 2, 554, 96, 96, 2, "{{qr_value}}"),
        _el("footer", "text", pad, 662, inner, 28, 2, "Thank you for shopping with us!", {"font_size": 10, "color": "#64748B", "text_align": "center"}),
    ]


def _screen_elements(width: int, height: int, primary: str, surface: str, title: str, subtitle: str) -> list[dict[str, Any]]:
    return [
        _el("topbar", "shape", 0, 0, width, 64, 1, style={"background_color": primary}),
        _el("brand", "text", 24, 16, 420, 32, 2, f"{{{{company.name}}}} · {title}", {"font_size": 20, "font_weight": "700", "color": "#FFFFFF"}),
        _el("search_bar", "shape", 24, 84, int(width * 0.56), 46, 2, style={"background_color": surface, "border_radius": 8}),
        _el("search_lbl", "text", 38, 96, int(width * 0.52), 24, 3, "Search product name or scan barcode...", {"font_size": 13, "color": "#64748B"}),
        _el("grid_box", "shape", 24, 146, int(width * 0.56), height - 170, 1, style={"background_color": "#F8FAFC", "border_radius": 10}),
        _el("grid_txt", "text", 40, 164, int(width * 0.52), 40, 2, subtitle, {"font_size": 14, "font_weight": "700", "color": "#0F172A"}),
        _el("cart_box", "shape", int(width * 0.60), 84, int(width * 0.37), height - 108, 1, style={"background_color": "#FFFFFF", "border_radius": 10}),
        _el("cart_hdr", "text", int(width * 0.62), 100, int(width * 0.33), 28, 2, "Cart · Customer: {{customer.name}}", {"font_size": 14, "font_weight": "700", "color": "#0F172A"}),
        _el("cart_totals", "text", int(width * 0.62), height - 150, int(width * 0.33), 72, 2, "Subtotal: {{totals.subtotal}}\nTax: {{totals.tax}} | Total: {{totals.grand_total}}", {"font_size": 13, "font_weight": "700", "color": "#0F172A"}),
        _el("pay_btn", "shape", int(width * 0.62), height - 70, int(width * 0.33), 44, 2, style={"background_color": primary, "border_radius": 8}),
        _el("pay_txt", "text", int(width * 0.62), height - 58, int(width * 0.33), 24, 3, "COMPLETE CHECKOUT", {"font_size": 14, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"}),
    ]


POS_TEMPLATE_SPECS: list[dict[str, Any]] = [
    {"category": "pos-main-screen", "title": "POS Main Screen — Classic", "config": _scene(1280, 800, "#F1F5F9", _screen_elements(1280, 800, "#1E293B", "#FFFFFF", "POS Classic", "Product Catalog & Barcode"))},
    {"category": "pos-main-screen", "title": "POS Main Screen — Modern", "config": _scene(1280, 800, "#EEF2FF", _screen_elements(1280, 800, "#4F46E5", "#FFFFFF", "POS Modern", "Quick Categories & Cards"))},
    {"category": "pos-compact-screen", "title": "POS Compact Screen — Compact", "config": _scene(1024, 768, "#F8FAFC", _screen_elements(1024, 768, "#0F766E", "#FFFFFF", "Compact POS", "Fast Counter Billing"))},
    {"category": "pos-compact-screen", "title": "POS Compact Screen — Advanced", "config": _scene(1024, 768, "#F1F5F9", _screen_elements(1024, 768, "#0369A1", "#FFFFFF", "Advanced Compact POS", "Multi-Price & Hold Cart"))},
    {"category": "pos-touch-interface", "title": "POS Touch Interface — Touch", "config": _scene(1280, 800, "#FFF7ED", _screen_elements(1280, 800, "#C2410C", "#FFFFFF", "Touch POS", "Large Touch Tiles"))},
    {"category": "pos-touch-interface", "title": "POS Touch Interface — Premium", "config": _scene(1280, 800, "#FAF5FF", _screen_elements(1280, 800, "#7E22CE", "#FFFFFF", "Premium Touch POS", "Touch + Customer Display"))},
    {"category": "pos-product-grid", "title": "POS Product Grid — Grid", "config": _scene(900, 720, "#FFFFFF", _screen_elements(900, 720, "#1D4ED8", "#F8FAFC", "Product Grid", "SKU, Price & Stock"))},
    {"category": "pos-product-grid", "title": "POS Product Grid — Category", "config": _scene(900, 720, "#F8FAFC", _screen_elements(900, 720, "#047857", "#FFFFFF", "Category Grid", "Department Tabs + Stock"))},
    {"category": "pos-cart-panel", "title": "POS Cart Panel — Compact", "config": _scene(420, 760, "#FFFFFF", _screen_elements(420, 760, "#334155", "#F8FAFC", "Cart Compact", "Qty, Rate & Net"))},
    {"category": "pos-cart-panel", "title": "POS Cart Panel — Detailed", "config": _scene(420, 760, "#F8FAFC", _screen_elements(420, 760, "#0F172A", "#FFFFFF", "Cart Detailed", "Discount, Tax & Balance"))},
    {"category": "pos-payment-screen", "title": "POS Payment Screen — Classic", "config": _scene(640, 720, "#FFFFFF", _screen_elements(640, 720, "#1E293B", "#F8FAFC", "Payment Classic", "Cash, UPI, Card & Change"))},
    {"category": "pos-payment-screen", "title": "POS Payment Screen — Modern", "config": _scene(640, 720, "#EEF2FF", _screen_elements(640, 720, "#4338CA", "#FFFFFF", "Payment Modern", "Split Payment & QR"))},
    {"category": "pos-thermal-receipt", "title": "POS Thermal Receipt — 80mm", "config": _scene(302, 720, "#FFFFFF", _thermal_receipt_elements(302, "#0F172A", "TAX INVOICE (80mm)"))},
    {"category": "pos-thermal-receipt", "title": "POS Thermal Receipt — 58mm", "config": _scene(219, 720, "#FFFFFF", _thermal_receipt_elements(219, "#1E293B", "RECEIPT (58mm)"))},
    {"category": "pos-invoice", "title": "POS Invoice — Classic", "config": _scene(794, 1123, "#FFFFFF", _thermal_receipt_elements(794, "#1E293B", "POS INVOICE"))},
    {"category": "pos-invoice", "title": "POS Invoice — Modern", "config": _scene(794, 1123, "#FFFFFF", _thermal_receipt_elements(794, "#4F46E5", "POS INVOICE"))},
    {"category": "pos-return-receipt", "title": "POS Return Receipt — Classic", "config": _scene(302, 720, "#FFFFFF", _thermal_receipt_elements(302, "#991B1B", "POS RETURN RECEIPT"))},
    {"category": "pos-return-receipt", "title": "POS Return Receipt — Modern", "config": _scene(302, 720, "#FFFFFF", _thermal_receipt_elements(302, "#B91C1C", "RETURN / REFUND"))},
    {"category": "pos-closing-report", "title": "POS Closing Report — Compact", "config": _scene(794, 1123, "#FFFFFF", _thermal_receipt_elements(794, "#0F766E", "POS CLOSING REPORT (COMPACT)"))},
    {"category": "pos-closing-report", "title": "POS Closing Report — Detailed", "config": _scene(794, 1123, "#FFFFFF", _thermal_receipt_elements(794, "#0369A1", "POS CLOSING & RECONCILIATION"))},
]


def seed_pos_templates(user=None) -> list[int]:
    """Idempotently seed the 20 POS DesignTemplate records in the active DB."""
    from content_studio.models import DesignTemplate

    ids: list[int] = []
    for spec in POS_TEMPLATE_SPECS:
        obj, created = DesignTemplate.objects.get_or_create(
            category=spec["category"],
            title=spec["title"],
            defaults={
                "width": spec["config"]["project"]["width"],
                "height": spec["config"]["project"]["height"],
                "config": spec["config"],
                "is_active": True,
            },
        )
        if not created and obj.config != spec["config"]:
            obj.config = spec["config"]
            obj.width = spec["config"]["project"]["width"]
            obj.height = spec["config"]["project"]["height"]
            obj.save(update_fields=["config", "width", "height"])
        ids.append(obj.id)
    return ids
