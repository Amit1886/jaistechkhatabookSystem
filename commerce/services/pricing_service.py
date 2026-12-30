"""
Product Pricing Service (Basic, Advanced, Super Advanced).
Uses pure Decimal arithmetic with safe zero-division guards.
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional


Q2 = Decimal("0.01")
Q4 = Decimal("0.0001")
HUNDRED = Decimal("100")


def _d(val: Any) -> Decimal:
    if val is None or val == "":
        return Decimal("0.00")
    return Decimal(str(val))


def q2(val: Decimal) -> Decimal:
    return val.quantize(Q2, rounding=ROUND_HALF_UP)


def calculate_pricing_metrics(
    *,
    purchase_price: Any = 0,
    selling_price: Any = 0,
    gst_rate: Any = 0,
    gst_inclusive_purchase: bool = False,
    gst_inclusive_sale: bool = False,
    purchase_discount_percent: Any = 0,
    sale_discount_percent: Any = 0,
    freight_per_unit: Any = 0,
    other_charges_per_unit: Any = 0,
) -> Dict[str, Any]:
    """
    Calculate shopkeeper-friendly and tax-aware pricing metrics.
    Recoverable input GST is excluded from cost; output GST is excluded from revenue.
    """
    raw_purchase = max(_d(purchase_price), Decimal("0.00"))
    raw_sale = max(_d(selling_price), Decimal("0.00"))
    gst = max(_d(gst_rate), Decimal("0.00"))
    p_disc = min(max(_d(purchase_discount_percent), Decimal("0.00")), HUNDRED)
    s_disc = min(max(_d(sale_discount_percent), Decimal("0.00")), HUNDRED)
    freight = max(_d(freight_per_unit), Decimal("0.00"))
    other = max(_d(other_charges_per_unit), Decimal("0.00"))

    # Apply discounts
    discounted_purchase = raw_purchase * (HUNDRED - p_disc) / HUNDRED
    discounted_sale = raw_sale * (HUNDRED - s_disc) / HUNDRED

    # Strip GST if inclusive so profit is never inflated by recoverable GST
    gst_divisor = Decimal("1.00") + (gst / HUNDRED)
    if gst_inclusive_purchase and gst > 0:
        base_cost = discounted_purchase / gst_divisor
        input_gst = discounted_purchase - base_cost
    else:
        base_cost = discounted_purchase
        input_gst = base_cost * (gst / HUNDRED)

    if gst_inclusive_sale and gst > 0:
        net_selling_price = discounted_sale / gst_divisor
        output_gst = discounted_sale - net_selling_price
    else:
        net_selling_price = discounted_sale
        output_gst = net_selling_price * (gst / HUNDRED)

    landed_cost = base_cost + freight + other
    gross_profit = net_selling_price - landed_cost

    if net_selling_price > 0:
        gross_margin_pct = (gross_profit / net_selling_price) * HUNDRED
    else:
        gross_margin_pct = Decimal("0.00")

    if landed_cost > 0:
        markup_pct = (gross_profit / landed_cost) * HUNDRED
    else:
        markup_pct = Decimal("0.00")

    return {
        "base_cost": q2(base_cost),
        "landed_cost": q2(landed_cost),
        "input_gst": q2(input_gst),
        "output_gst": q2(output_gst),
        "net_selling_price": q2(net_selling_price),
        "gross_profit": q2(gross_profit),
        "gross_margin_pct": q2(gross_margin_pct),
        "markup_pct": q2(markup_pct),
    }


def validate_selling_price(
    *,
    product,
    proposed_price: Any,
    user=None,
    allow_override: bool = False,
) -> Decimal:
    """
    Validate proposed selling price against product.min_selling_price.
    Raises ValueError if below minimum and override is not authorized.
    """
    price = _d(proposed_price)
    if price < 0:
        raise ValueError("Selling price negative nahi ho sakta.")
    min_price = _d(getattr(product, "min_selling_price", 0))
    if min_price > 0 and price < min_price:
        if allow_override and user is not None and (getattr(user, "is_superuser", False) or getattr(user, "is_staff", False)):
            return q2(price)
        raise ValueError(
            f"Selling price ₹{q2(price)} minimum allowed price ₹{q2(min_price)} se kam hai. "
            "Authorized manager override ke bina sale allowed nahi hai."
        )
    return q2(price)


def record_price_change(
    *,
    product,
    old_purchase_price: Any,
    new_purchase_price: Any,
    old_selling_price: Any,
    new_selling_price: Any,
    user=None,
    reason: str = "",
) -> Optional[Any]:
    """Record a ProductPriceHistory entry when purchase or selling price changes."""
    from commerce.models import ProductPriceHistory

    old_p = q2(_d(old_purchase_price))
    new_p = q2(_d(new_purchase_price))
    old_s = q2(_d(old_selling_price))
    new_s = q2(_d(new_selling_price))
    if old_p == new_p and old_s == new_s:
        return None
    owner = getattr(product, "owner", None) or user
    if owner is None:
        return None
    return ProductPriceHistory.objects.create(
        owner=owner,
        product=product,
        old_purchase_price=old_p,
        new_purchase_price=new_p,
        old_selling_price=old_s,
        new_selling_price=new_s,
        changed_by=user,
        reason=(reason or "")[:255],
    )
