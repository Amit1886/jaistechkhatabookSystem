"""Self-Checkout Design & Template Factory (14 categories x 2 variants = 28 templates)."""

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


def build_self_checkout_config(
    width: int,
    height: int,
    bg: str,
    primary: str,
    surface: str,
    title: str,
    subtitle: str,
    cta_text: str,
) -> dict[str, Any]:
    return {
        "project": {"width": width, "height": height, "background_color": bg},
        "elements": [
            _el("hdr_bg", "shape", 0, 0, width, 88, 1, style={"background_color": primary}),
            _el("co_brand", "text", 32, 24, width - 64, 40, 2, f"{{{{company.name}}}} · {title}", {"font_size": 24, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"}),
            _el("card_bg", "shape", 40, 120, width - 80, height - 260, 1, style={"background_color": surface, "border_radius": 16}),
            _el("sub_txt", "text", 72, 160, width - 144, 60, 2, subtitle, {"font_size": 18, "font_weight": "700", "color": "#0F172A", "text_align": "center"}),
            _el("data_blk", "text", 72, 240, width - 144, 180, 2, "Customer: {{customer.name}}\nSubtotal: {{totals.subtotal}} | Discount: {{totals.discount}}\nTax: {{totals.tax}} | Net Payable: {{totals.grand_total}}", {"font_size": 16, "color": "#334155", "text_align": "center"}),
            _el("qr_code", "qr", (width - 120) // 2, height - 320, 120, 120, 2, "{{qr_value}}"),
            _el("cta_bg", "shape", 80, height - 120, width - 160, 64, 2, style={"background_color": primary, "border_radius": 12}),
            _el("cta_lbl", "text", 80, height - 102, width - 160, 32, 3, cta_text, {"font_size": 18, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"}),
        ],
    }


SELF_CHECKOUT_CATEGORIES: list[tuple[str, str, str, str]] = [
    ("sc-welcome", "Welcome Screen", "Tap to start your self-checkout", "START CHECKOUT"),
    ("sc-language", "Language Selection", "Choose your preferred language", "CONTINUE"),
    ("sc-product-browse", "Product Browsing", "Browse popular store items", "ADD TO CART"),
    ("sc-product-search", "Product Search & Barcode", "Scan barcode or search product", "SCAN / SEARCH"),
    ("sc-category-nav", "Category Navigation", "Select a product department", "VIEW ITEMS"),
    ("sc-product-detail", "Product Detail", "Price, stock & product info", "ADD ITEM"),
    ("sc-cart-edit", "Cart & Item Editing", "Review items, qty & remove", "PROCEED TO PAY"),
    ("sc-qty-summary", "Quantity & Price Summary", "Gross, discount, tax & net", "CONFIRM TOTAL"),
    ("sc-discount-promo", "Discount & Promotion", "Apply coupon or store offer", "APPLY OFFER"),
    ("sc-customer-id", "Customer Identification", "Enter phone or continue as guest", "CONTINUE"),
    ("sc-loyalty-rewards", "Loyalty & Rewards", "Redeem available reward points", "REDEEM POINTS"),
    ("sc-payment-select", "Payment Method Selection", "Choose UPI, Card or Wallet", "PAY NOW"),
    ("sc-payment-process", "Payment Processing", "Verifying payment with gateway", "VERIFYING..."),
    ("sc-order-complete", "Order Completion & Receipt", "Thank you! Collect your receipt", "DONE"),
]

SELF_CHECKOUT_TEMPLATE_SPECS: list[dict[str, Any]] = []
for slug, label, subtitle, cta in SELF_CHECKOUT_CATEGORIES:
    SELF_CHECKOUT_TEMPLATE_SPECS.append({
        "category": slug,
        "title": f"{label} — Classic",
        "config": build_self_checkout_config(1080, 1440, "#F8FAFC", "#1E293B", "#FFFFFF", f"{label} (Classic)", subtitle, cta),
    })
    SELF_CHECKOUT_TEMPLATE_SPECS.append({
        "category": slug,
        "title": f"{label} — Modern",
        "config": build_self_checkout_config(1080, 1440, "#EEF2FF", "#4F46E5", "#FFFFFF", f"{label} (Modern)", subtitle, cta),
    })


def seed_self_checkout_templates(user=None) -> list[int]:
    """Idempotently seed the 28 Self-Checkout DesignTemplate records in the active DB."""
    from content_studio.models import DesignTemplate

    ids: list[int] = []
    for spec in SELF_CHECKOUT_TEMPLATE_SPECS:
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
