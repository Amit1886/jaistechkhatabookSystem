"""
Step 14: Partner Ecosystem & Commission Engine Service.
Reuses commission.CommissionRule / CommissionScheme and pure Decimal arithmetic.
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional

Q2 = Decimal("0.01")
ZERO = Decimal("0.00")
HUNDRED = Decimal("100")


def _q2(val: Any) -> Decimal:
    if val is None:
        return ZERO
    return Decimal(str(val)).quantize(Q2, rounding=ROUND_HALF_UP)


def validate_partner_hierarchy(partner_id: int, parent_id: Optional[int], parent_map: Dict[int, Optional[int]]) -> None:
    """
    Validate partner parent-child assignment.
    Rejects self-parenting and circular hierarchies.
    """
    if parent_id is None:
        return
    if partner_id == parent_id:
        raise ValueError("Circular hierarchy: partner cannot be its own parent.")
    visited = {partner_id}
    curr = parent_id
    while curr is not None:
        if curr in visited:
            raise ValueError("Circular hierarchy detected in partner chain.")
        visited.add(curr)
        curr = parent_map.get(curr)


def calculate_partner_commission(
    *,
    eligible_sales_amount: Any,
    returned_amount: Any = 0,
    commission_type: str = "percent",
    rate_or_amount: Optional[Any] = None,
    max_commission: Optional[Any] = None,
    is_cancelled: bool = False,
    is_posted: bool = True,
) -> Dict[str, Any]:
    """
    Calculate partner commission from eligible posted sales only.
    Never invents a commission rate if rate_or_amount is None.
    """
    if is_cancelled or not is_posted:
        return {
            "eligible": False,
            "net_sales": ZERO,
            "commission_amount": ZERO,
            "reason": "Cancelled or unposted transaction excluded.",
        }
    if rate_or_amount is None:
        raise ValueError("Commission rate or fixed amount is required (never fabricated).")

    gross = _q2(eligible_sales_amount)
    returned = _q2(returned_amount)
    net_sales = max(gross - returned, ZERO)
    if net_sales == ZERO:
        return {
            "eligible": False,
            "net_sales": ZERO,
            "commission_amount": ZERO,
            "reason": "Net eligible sales is zero after returns.",
        }

    rate = _q2(rate_or_amount)
    if rate < ZERO:
        raise ValueError("Commission rate cannot be negative.")

    if commission_type == "fixed":
        comm = rate
    else:
        comm = _q2(net_sales * rate / HUNDRED)

    if max_commission is not None:
        cap = _q2(max_commission)
        if comm > cap:
            comm = cap

    return {
        "eligible": True,
        "net_sales": net_sales,
        "commission_amount": comm,
        "reason": "OK",
    }


def approve_commission_payout(*, creator_id: int, approver_id: int, amount: Any, idempotency_key: str, processed_keys: set) -> Dict[str, Any]:
    """
    Approve and process partner commission payout with SoD and idempotency.
    """
    if creator_id == approver_id:
        raise ValueError("Segregation of Duties: creator cannot approve their own commission payout.")
    if idempotency_key in processed_keys:
        return {"status": "duplicate_ignored", "idempotency_key": idempotency_key, "amount": _q2(amount)}
    processed_keys.add(idempotency_key)
    return {"status": "paid", "idempotency_key": idempotency_key, "amount": _q2(amount)}


def get_partner_hindi_summary(
    *,
    total_sales: Any,
    earned_commission: Any,
    approved_commission: Any,
    paid_commission: Any,
    hold_reason: str = "",
) -> Dict[str, Any]:
    """Return beginner-friendly Hindi summary for partner dashboard."""
    earned = _q2(earned_commission)
    paid = _q2(paid_commission)
    pending = max(earned - paid, ZERO)
    return {
        "total_sales": _q2(total_sales),
        "earned_commission": earned,
        "approved_commission": _q2(approved_commission),
        "paid_commission": paid,
        "pending_commission": pending,
        "hindi_labels": {
            "sales": f"कितनी बिक्री हुई: ₹{_q2(total_sales)}",
            "earned": f"कितनी commission बनी: ₹{earned}",
            "approved": f"कितनी approve हुई: ₹{_q2(approved_commission)}",
            "paid": f"कितना भुगतान हुआ: ₹{paid}",
            "pending": f"कितना बाकी है: ₹{pending}",
            "hold": f"भुगतान क्यों रुका है: {hold_reason or 'कोई रुकावट नहीं'}",
        },
    }
