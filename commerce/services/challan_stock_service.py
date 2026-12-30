from __future__ import annotations

from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from commerce.models import DeliveryChallan, Stock, StockEntry


def _reconcile_aggregate_transit(product_id: int, warehouse_id: int, stock: Stock) -> None:
    transit_in = (
        StockEntry.objects.filter(
            product_id=product_id,
            warehouse_id=warehouse_id,
            movement_type="TRANSIT_IN",
        ).aggregate(total=Sum("quantity"))["total"]
        or Decimal("0.00")
    )
    transit_rev = (
        StockEntry.objects.filter(
            product_id=product_id,
            warehouse_id=warehouse_id,
            movement_type="TRANSIT_REVERSAL",
        ).aggregate(total=Sum("quantity"))["total"]
        or Decimal("0.00")
    )
    net_ledger = transit_in - transit_rev
    if net_ledger != stock.in_transit_quantity:
        raise ValidationError(
            f"Transit reconciliation mismatch for product {product_id} @ warehouse {warehouse_id}: "
            f"ledger={net_ledger}, stock={stock.in_transit_quantity}."
        )


def _resolve_item_warehouse(challan: DeliveryChallan, item) -> int:
    if challan.sales_order_id and challan.sales_order.owner_id != challan.owner_id:
        raise PermissionDenied("Cross-owner sales order reference.")

    item_wh = None
    if item.source_order_item_id:
        if item.source_order_item.order.owner_id != challan.owner_id:
            raise PermissionDenied("Cross-owner order item reference.")
        item_wh = item.source_order_item.warehouse

    order_wh = challan.sales_order.warehouse if challan.sales_order_id else None
    if item_wh and order_wh and item_wh.id != order_wh.id:
        raise ValidationError(f"Conflicting warehouse references for item {item.id}.")

    wh = item_wh or order_wh
    if not wh:
        raise ValidationError(f"Missing warehouse reference for item {item.id}.")
    return wh.id


@transaction.atomic
def issue_delivery_challan(challan_id: int, user) -> DeliveryChallan:
    challan = DeliveryChallan.objects.select_for_update().select_related("sales_order__warehouse").get(id=challan_id)
    if challan.owner_id != user.id:
        raise PermissionDenied("You do not have permission to issue this challan.")
    if challan.status != "draft":
        raise ValidationError(f"Cannot issue challan in '{challan.status}' state.")

    items = list(
        challan.items.select_related("product", "source_order_item__warehouse", "source_order_item__order").order_by("id")
    )
    if not items:
        raise ValidationError("Cannot issue a challan with no items.")

    resolved = []
    for item in items:
        if not item.product_id:
            raise ValidationError(f"Challan item {item.id} has no linked product.")
        qty = Decimal(item.dispatched_qty)
        if qty <= Decimal("0.00") or qty % Decimal("1.00") != Decimal("0.00"):
            raise ValidationError(f"Dispatched quantity must be a positive whole number (got {qty}).")
        wh_id = _resolve_item_warehouse(challan, item)
        resolved.append((item, item.product_id, wh_id, qty))

    pairs = sorted({(pid, wid) for _, pid, wid, _ in resolved})
    locked_stocks = {}
    for pid, wid in pairs:
        Stock.objects.get_or_create(product_id=pid, warehouse_id=wid, defaults={"quantity": 0})
        stock = Stock.objects.select_for_update().get(product_id=pid, warehouse_id=wid)
        _reconcile_aggregate_transit(pid, wid, stock)
        locked_stocks[(pid, wid)] = stock

    needed_by_pair = {}
    for _, pid, wid, qty in resolved:
        needed_by_pair[(pid, wid)] = needed_by_pair.get((pid, wid), 0) + int(qty)

    for (pid, wid), needed in needed_by_pair.items():
        if locked_stocks[(pid, wid)].quantity < needed:
            raise ValidationError(
                f"Insufficient stock for product {pid} @ warehouse {wid}: "
                f"available={locked_stocks[(pid, wid)].quantity}, required={needed}."
            )

    today = timezone.localdate()
    for item, pid, wid, qty in resolved:
        stock = locked_stocks[(pid, wid)]
        stock.quantity -= int(qty)
        stock.in_transit_quantity += qty
        stock.save(update_fields=["quantity", "in_transit_quantity", "updated_at"])

        StockEntry.objects.create(
            product_id=pid,
            warehouse_id=wid,
            challan=challan,
            challan_item=item,
            quantity=qty,
            entry_type="OUT",
            movement_type="CHALLAN_ISSUE",
            idempotency_key=f"CHALLAN_ISSUE:challan:{challan.id}:item:{item.id}",
            date=today,
        )
        StockEntry.objects.create(
            product_id=pid,
            warehouse_id=wid,
            challan=challan,
            challan_item=item,
            quantity=qty,
            entry_type="IN",
            movement_type="TRANSIT_IN",
            idempotency_key=f"TRANSIT_IN:challan:{challan.id}:item:{item.id}",
            date=today,
        )

    challan.status = "issued"
    update_fields = ["status"]
    if hasattr(challan, "issued_at"):
        challan.issued_at = timezone.now()
        update_fields.append("issued_at")
    if hasattr(challan, "issued_by"):
        challan.issued_by = user
        update_fields.append("issued_by")
    challan.save(update_fields=update_fields)
    return challan


@transaction.atomic
def cancel_delivery_challan(challan_id: int, user) -> DeliveryChallan:
    challan = DeliveryChallan.objects.select_for_update().select_related("sales_order__warehouse").get(id=challan_id)
    if challan.owner_id != user.id:
        raise PermissionDenied("You do not have permission to cancel this challan.")

    if challan.status == "draft":
        challan.status = "cancelled"
        update_fields = ["status"]
        if hasattr(challan, "cancelled_at"):
            challan.cancelled_at = timezone.now()
            update_fields.append("cancelled_at")
        if hasattr(challan, "cancelled_by"):
            challan.cancelled_by = user
            update_fields.append("cancelled_by")
        challan.save(update_fields=update_fields)
        return challan

    if challan.status != "issued":
        raise ValidationError(f"Cannot cancel challan in '{challan.status}' state.")

    items = list(
        challan.items.select_related("product", "source_order_item__warehouse", "source_order_item__order").order_by("id")
    )
    resolved = []
    for item in items:
        wh_id = _resolve_item_warehouse(challan, item)
        resolved.append((item, item.product_id, wh_id, Decimal(item.dispatched_qty)))

    pairs = sorted({(pid, wid) for _, pid, wid, _ in resolved})
    locked_stocks = {}
    for pid, wid in pairs:
        stock = Stock.objects.select_for_update().get(product_id=pid, warehouse_id=wid)
        _reconcile_aggregate_transit(pid, wid, stock)
        locked_stocks[(pid, wid)] = stock

    for item, pid, wid, qty in resolved:
        t_in = (
            StockEntry.objects.filter(
                challan=challan,
                challan_item=item,
                movement_type="TRANSIT_IN",
            ).aggregate(total=Sum("quantity"))["total"]
            or Decimal("0.00")
        )
        t_rev = (
            StockEntry.objects.filter(
                challan=challan,
                challan_item=item,
                movement_type="TRANSIT_REVERSAL",
            ).aggregate(total=Sum("quantity"))["total"]
            or Decimal("0.00")
        )
        remaining = t_in - t_rev
        if remaining != qty:
            raise ValidationError(
                f"Cannot cancel challan item {item.id}: remaining transit ({remaining}) != dispatched ({qty})."
            )
        if locked_stocks[(pid, wid)].in_transit_quantity < qty:
            raise ValidationError(
                f"Insufficient aggregate transit for product {pid} @ warehouse {wid}."
            )

    today = timezone.localdate()
    for item, pid, wid, qty in resolved:
        stock = locked_stocks[(pid, wid)]
        stock.quantity += int(qty)
        stock.in_transit_quantity -= qty
        stock.save(update_fields=["quantity", "in_transit_quantity", "updated_at"])

        StockEntry.objects.create(
            product_id=pid,
            warehouse_id=wid,
            challan=challan,
            challan_item=item,
            quantity=qty,
            entry_type="IN",
            movement_type="CHALLAN_CANCEL_REVERSAL",
            idempotency_key=f"CHALLAN_CANCEL_REVERSAL:challan:{challan.id}:item:{item.id}",
            date=today,
        )
        StockEntry.objects.create(
            product_id=pid,
            warehouse_id=wid,
            challan=challan,
            challan_item=item,
            quantity=qty,
            entry_type="OUT",
            movement_type="TRANSIT_REVERSAL",
            idempotency_key=f"TRANSIT_REVERSAL:challan:{challan.id}:item:{item.id}",
            date=today,
        )

    challan.status = "cancelled"
    update_fields = ["status"]
    if hasattr(challan, "cancelled_at"):
        challan.cancelled_at = timezone.now()
        update_fields.append("cancelled_at")
    if hasattr(challan, "cancelled_by"):
        challan.cancelled_by = user
        update_fields.append("cancelled_by")
    challan.save(update_fields=update_fields)
    return challan
