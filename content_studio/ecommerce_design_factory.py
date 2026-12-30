"""E-Commerce Design & Template Factory (18 categories x 2 variants = 36 templates)."""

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


def build_ecommerce_config(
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
            _el("nav_bg", "shape", 0, 0, width, 72, 1, style={"background_color": primary}),
            _el("store_brand", "text", 32, 20, width - 64, 32, 2, f"{{{{company.name}}}} · {title}", {"font_size": 22, "font_weight": "700", "color": "#FFFFFF"}),
            _el("hero_card", "shape", 32, 96, width - 64, height - 220, 1, style={"background_color": surface, "border_radius": 14}),
            _el("hero_title", "text", 64, 128, width - 128, 48, 2, subtitle, {"font_size": 20, "font_weight": "700", "color": "#0F172A"}),
            _el("data_blk", "text", 64, 192, width - 128, 160, 2, "Customer: {{customer.name}} | Order: {{document.number}}\nSubtotal: {{totals.subtotal}} | Discount: {{totals.discount}}\nTax: {{totals.tax}} | Total: {{totals.grand_total}}", {"font_size": 15, "color": "#334155"}),
            _el("cta_bg", "shape", 64, height - 104, 240, 48, 2, style={"background_color": primary, "border_radius": 8}),
            _el("cta_lbl", "text", 64, height - 92, 240, 24, 3, cta_text, {"font_size": 15, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"}),
        ],
    }


ECOMMERCE_TEMPLATE_CATEGORIES: list[tuple[str, str, str, str]] = [
    ("ecom-home", "E-Commerce Home Page", "Featured collections & bestsellers", "SHOP NOW"),
    ("ecom-header", "Store Header & Navigation", "Brand logo, search & categories", "BROWSE"),
    ("ecom-footer", "Store Footer", "Store policies, links & support", "CONTACT US"),
    ("ecom-product-list", "Product Listing Page", "Filterable catalog with stock & price", "ADD TO CART"),
    ("ecom-category", "Product Category Page", "Department showcase & filters", "EXPLORE"),
    ("ecom-search", "Product Search Results", "Matching products & sort options", "VIEW PRODUCT"),
    ("ecom-product-detail", "Product Detail Page", "Gallery, variants, price & stock", "ADD TO BAG"),
    ("ecom-product-gallery", "Product Gallery & Media", "High-res product photos & zoom", "VIEW GALLERY"),
    ("ecom-product-variant", "Product Variant & Options", "Size, color & SKU selector", "SELECT VARIANT"),
    ("ecom-cart", "Shopping Cart", "Cart items, qty & order totals", "CHECKOUT"),
    ("ecom-mini-cart", "Mini Cart & Drawer", "Quick cart summary & checkout", "VIEW CART"),
    ("ecom-wishlist", "Wishlist", "Saved favorite products", "MOVE TO CART"),
    ("ecom-login", "Customer Login & Registration", "Sign in or create store account", "SIGN IN"),
    ("ecom-account", "Customer Account & Profile", "Orders, addresses & profile", "MANAGE ACCOUNT"),
    ("ecom-address", "Address & Delivery Selection", "Shipping address & delivery slot", "DELIVER HERE"),
    ("ecom-checkout", "Checkout & Order Summary", "Items, shipping, tax & net total", "PLACE ORDER"),
    ("ecom-payment", "Payment Selection & Status", "UPI, Card, NetBanking & status", "PAY NOW"),
    ("ecom-order-confirm", "Order Confirmation & Tracking", "Order confirmed & live tracking", "TRACK ORDER"),
]

ECOMMERCE_TEMPLATE_SPECS: list[dict[str, Any]] = []
for slug, label, subtitle, cta in ECOMMERCE_TEMPLATE_CATEGORIES:
    ECOMMERCE_TEMPLATE_SPECS.append({
        "category": slug,
        "title": f"{label} — Classic",
        "config": build_ecommerce_config(1440, 900, "#F8FAFC", "#1E293B", "#FFFFFF", f"{label} (Classic)", subtitle, cta),
    })
    ECOMMERCE_TEMPLATE_SPECS.append({
        "category": slug,
        "title": f"{label} — Modern",
        "config": build_ecommerce_config(1440, 900, "#EEF2FF", "#4F46E5", "#FFFFFF", f"{label} (Modern)", subtitle, cta),
    })


def seed_ecommerce_templates(user=None) -> list[int]:
    """Idempotently seed the 36 E-Commerce DesignTemplate records in the active DB."""
    from content_studio.models import DesignTemplate

    ids: list[int] = []
    for spec in ECOMMERCE_TEMPLATE_SPECS:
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
