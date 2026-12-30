"""Safe, database-backed dynamic values for Studio scenes and exports."""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from commerce.models import Product
from crm.models import CustomerProfile

TOKEN_PATTERN = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")
DYNAMIC_FIELD_KEYS = (
    "business_name", "product_name", "price", "sale_price", "discount",
    "phone", "website", "address", "offer", "customer_name",
)


def _profile(user):
    try:
        return user.userprofile
    except Exception:
        return None


def product_queryset(user):
    queryset = Product.objects.select_related("owner").order_by("name", "id")
    return queryset if user.is_superuser else queryset.filter(owner=user)


def customer_queryset(user):
    queryset = CustomerProfile.objects.select_related("user", "company").order_by("user__full_name", "user__username")
    if user.is_superuser:
        return queryset
    profile = _profile(user)
    company = getattr(profile, "company", None)
    return queryset.filter(company=company) if company else queryset.none()


def _decimal(value: Any) -> Decimal | None:
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _clean(value: Any) -> str:
    return "" if value is None else str(value)


def _brand_value(brand_kit, field: str, fallback: str = "") -> str:
    return _clean(getattr(brand_kit, field, "") or fallback)


def build_dynamic_context(owner, project=None) -> dict[str, str]:
    """Build a tenant-scoped context without evaluating arbitrary template code."""
    metadata = getattr(project, "metadata", {}) if project is not None else {}
    metadata = metadata if isinstance(metadata, dict) else {}
    source = metadata.get("dynamic_source", {})
    source = source if isinstance(source, dict) else {}
    brand = getattr(project, "brand_kit", None) if project is not None else None
    profile = _profile(owner)

    business_name = _brand_value(brand, "business_name", _clean(getattr(profile, "business_name", "") or getattr(owner, "business_name", "")))
    phone = _brand_value(brand, "phone", _clean(getattr(owner, "mobile", "")))
    email = _brand_value(brand, "email", _clean(getattr(owner, "email", "")))
    website = _brand_value(brand, "website", _clean(getattr(profile, "website", "")))
    address = _brand_value(brand, "address", _clean(getattr(profile, "address", "")))

    product = None
    product_id = source.get("product_id")
    if product_id:
        product = product_queryset(owner).filter(pk=product_id).first()
    if product is None and isinstance(metadata.get("source"), dict):
        legacy_product_id = metadata["source"].get("product_id")
        if legacy_product_id:
            product = product_queryset(owner).filter(pk=legacy_product_id).first()

    customer = None
    customer_id = source.get("customer_id")
    if customer_id:
        customer = customer_queryset(owner).filter(pk=customer_id).first()

    price = _decimal(getattr(product, "price", None))
    sale_price = _decimal(source.get("sale_price"))
    if sale_price is None:
        sale_price = price
    discount = ""
    if price is not None and sale_price is not None and price > 0:
        discount = f"{((price - sale_price) / price * Decimal('100')).quantize(Decimal('0.01'))}%"

    customer_name = ""
    if customer:
        customer_name = customer.user.get_full_name().strip() or _clean(customer.user.username)

    return {
        "business_name": business_name,
        "product_name": _clean(getattr(product, "name", "")),
        "price": _clean(price),
        "sale_price": _clean(sale_price),
        "discount": discount,
        "phone": phone,
        "email": email,
        "website": website,
        "address": address,
        "offer": _clean(source.get("offer") or metadata.get("offer")),
        "customer_name": customer_name,
    }


def resolve_dynamic_text(value: Any, context: dict[str, str]) -> str:
    """Replace only whitelisted {{field}} tokens; unknown tokens remain visible."""
    source = _clean(value)

    def replacement(match):
        key = match.group(1)
        return _clean(context[key]) if key in DYNAMIC_FIELD_KEYS else match.group(0)

    return TOKEN_PATTERN.sub(replacement, source)


def dynamic_catalog(owner, project=None) -> dict:
    context = build_dynamic_context(owner, project)
    products = [{"id": product.pk, "name": product.name, "price": str(product.price)} for product in product_queryset(owner)[:100]]
    customers = [{"id": customer.pk, "name": customer.user.get_full_name().strip() or customer.user.username} for customer in customer_queryset(owner)[:100]]
    return {
        "fields": [{"key": key, "token": "{{" + key + "}}", "value": context.get(key, "")} for key in DYNAMIC_FIELD_KEYS],
        "products": products,
        "customers": customers,
    }