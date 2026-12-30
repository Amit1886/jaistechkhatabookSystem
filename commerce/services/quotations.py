from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable

from django.db import IntegrityError, transaction
from django.utils import timezone

from commerce.models import Order, OrderItem, Product, Quotation, QuotationAuditLog, QuotationItem, Warehouse
from core.services.business_context import authorize_user_permission, resolve_business_owner


_CENT = Decimal("0.01")


def _decimal(value, field_name: str, *, default: Decimal | None = None) -> Decimal:
    if value is None:
        if default is None:
            raise QuotationConversionError(f"{field_name} is required.")
        value = default
    try:
        amount = Decimal(str(value))
        if not amount.is_finite():
            raise InvalidOperation
        return amount.quantize(_CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise QuotationConversionError(f"{field_name} must be a valid decimal amount.") from exc


def add_audit_log(
    *,
    quotation: Quotation,
    action: str,
    from_status: str | None = None,
    to_status: str | None = None,
    performed_by=None,
    note: str = "",
) -> None:
    QuotationAuditLog.objects.create(
        quotation=quotation,
        action=(action or "").strip()[:40] or "action",
        from_status=(from_status or "").strip()[:16],
        to_status=(to_status or "").strip()[:16],
        performed_by=performed_by,
        note=(note or "").strip()[:255],
    )


class QuotationConversionError(ValueError):
    pass


def assert_status_transition(quotation: Quotation, to_status: str) -> None:
    cur = (quotation.status or "").strip().lower()
    nxt = (to_status or "").strip().lower()

    if cur == Quotation.Status.CONVERTED:
        raise ValueError("Converted quotation cannot be changed.")

    if cur == Quotation.Status.REJECTED and nxt != Quotation.Status.REJECTED:
        raise ValueError("Rejected quotation cannot be changed.")

    if nxt == Quotation.Status.APPROVED and cur not in {
        Quotation.Status.SENT,
        Quotation.Status.VERIFIED,
    }:
        raise ValueError("Only Sent or Verified quotations can be approved internally.")

    if nxt == Quotation.Status.CONVERTED and cur != Quotation.Status.APPROVED:
        raise ValueError("Only Approved quotations can be Converted.")

    if nxt == Quotation.Status.VERIFIED and cur != Quotation.Status.SENT:
        raise ValueError("Only Sent quotations can be Verified.")

    if nxt == Quotation.Status.REJECTED and cur not in {
        Quotation.Status.DRAFT,
        Quotation.Status.SENT,
        Quotation.Status.VERIFIED,
        Quotation.Status.APPROVED,
    }:
        raise ValueError("Only Draft, Sent, Verified, or Approved quotations can be rejected.")


def _assert_status_actor(quotation: Quotation, actor) -> None:
    if not actor or not getattr(actor, "is_authenticated", False) or not getattr(actor, "is_active", True):
        raise QuotationConversionError("A valid actor is required for quotation status changes.")
    if not getattr(actor, "is_superuser", False) and actor.id != quotation.party.owner_id:
        raise QuotationConversionError("Only the quotation tenant owner or a superuser can change its status.")


@transaction.atomic
def transition_status(
    *,
    quotation_id: int,
    to_status: str,
    performed_by=None,
    action: str,
    note: str = "",
) -> Quotation:
    quotation = Quotation.objects.select_for_update().select_related("party", "warehouse", "converted_order").get(
        id=quotation_id
    )
    from_status = quotation.status
    _assert_status_actor(quotation, performed_by)
    assert_status_transition(quotation, to_status)

    quotation.status = to_status
    quotation.save(update_fields=["status"])
    add_audit_log(
        quotation=quotation,
        action=action,
        from_status=from_status,
        to_status=to_status,
        performed_by=performed_by,
        note=note,
    )
    return quotation


def assert_convertible(quotation: Quotation) -> None:
    if quotation.is_expired:
        raise QuotationConversionError("Cannot convert an expired quotation.")
    if quotation.status == Quotation.Status.REJECTED:
        raise QuotationConversionError("Rejected quotations cannot be converted.")
    if quotation.status != Quotation.Status.APPROVED:
        raise QuotationConversionError(
            f"Only Approved quotations can be converted; this quotation is {quotation.status!r}."
        )


@dataclass(frozen=True)
class QuotationLine:
    product_id: int
    qty: Decimal
    rate: Decimal
    tax_percent: Decimal
    discount_amount: Decimal
    warehouse_id: int | None
    source_quotation_item_id: int | None = None
    description: str = ""
    unit: str = ""
    source_line_total: Decimal = Decimal("0.00")
    discount_percent: Decimal = Decimal("0.00")
    source_product_name: str = ""
    source_discount_amount: Decimal = Decimal("0.00")
    source_tax_percent: Decimal = Decimal("0.00")


def build_lines_from_items(items: Iterable[QuotationItem]) -> list[QuotationLine]:
    lines: list[QuotationLine] = []
    for it in items:
        lines.append(
            QuotationLine(
                product_id=it.product_id,
                qty=_decimal(it.qty, "Quotation quantity"),
                rate=_decimal(it.rate, "Quotation rate"),
                tax_percent=_decimal(it.tax, "Quotation tax"),
                discount_amount=_decimal(it.discount, "Quotation discount"),
                warehouse_id=(int(it.warehouse_id) if it.warehouse_id else None),
                source_quotation_item_id=it.id,
                description=(it.product.description or ""),
                unit=(it.product.unit or ""),
                source_line_total=_decimal(it.total, "Quotation line total"),
                source_product_name=it.product.name,
                source_discount_amount=_decimal(it.discount, "Quotation discount"),
                source_tax_percent=_decimal(it.tax, "Quotation tax"),
            )
        )
    return lines


def _actor_belongs_to_owner(actor, owner) -> bool:
    if actor is None:
        return False
    if getattr(actor, "is_superuser", False):
        return True
    actor_owner = resolve_business_owner(actor)
    if actor_owner and getattr(actor_owner, "id", None) == getattr(owner, "id", None):
        return True
    agent_profile = getattr(actor, "field_agent_profile", None)
    return bool(
        agent_profile
        and getattr(agent_profile, "is_active", False)
        and getattr(agent_profile, "owner_id", None) == getattr(owner, "id", None)
    )


def _validate_global_warehouse(warehouse_id: int | None) -> int | None:
    if warehouse_id is None:
        return None
    try:
        normalized_id = int(warehouse_id)
    except (TypeError, ValueError) as exc:
        raise QuotationConversionError("The selected warehouse is invalid.") from exc
    if not Warehouse.objects.filter(pk=normalized_id).exists():
        raise QuotationConversionError("The selected warehouse does not exist.")
    return normalized_id


@transaction.atomic
def _convert_quotation_to_order_atomic(
    *,
    quotation_id: int,
    owner,
    actor,
    request=None,
    allow_edit: bool = True,
    lines: list[QuotationLine] | None = None,
    order_notes: str = "",
    order_warehouse_id: int | None = None,
    order_date: datetime | None = None,
    bill_sundry: list[dict] | None = None,
) -> Order:
    quotation = (
        Quotation.objects.select_for_update()
        .select_related("party", "warehouse", "converted_order", "created_by")
        .prefetch_related("items__product")
        .filter(id=quotation_id)
        .first()
    )
    if not quotation:
        raise QuotationConversionError("Quotation not found.")

    owner_id = getattr(owner, "id", None)
    if not owner_id:
        raise QuotationConversionError("A tenant owner is required.")
    if quotation.party.owner_id != owner_id:
        raise QuotationConversionError("Quotation belongs to a different tenant.")
    if not _actor_belongs_to_owner(actor, owner):
        raise QuotationConversionError("The conversion actor is not authorized for this tenant.")
    permitted, _reason = authorize_user_permission(
        actor,
        "create_order",
        request=request,
        resource=quotation,
        seller_id=getattr(owner, "seller_id", None),
    )
    if not permitted:
        raise QuotationConversionError("You do not have permission to convert quotations to orders.")

    existing_orders = list(
        Order.objects.select_for_update().filter(quotation_id=quotation.id).order_by("id")[:2]
    )
    if len(existing_orders) > 1:
        raise QuotationConversionError(
            "Multiple orders reference this quotation and require reconciliation."
        )
    existing = existing_orders[0] if existing_orders else None
    if existing:
        if (
            quotation.converted_order_id != existing.id
            or quotation.status != Quotation.Status.CONVERTED
            or existing.owner_id != owner_id
            or existing.party_id != quotation.party_id
        ):
            raise QuotationConversionError(
                "Existing quotation/order links are inconsistent and require reconciliation."
            )
        return existing
    if quotation.converted_order_id or quotation.status == Quotation.Status.CONVERTED:
        raise QuotationConversionError("Quotation conversion reference is invalid.")

    assert_convertible(quotation)

    source_items = list(
        quotation.items.select_for_update().select_related("product", "warehouse").order_by("id")
    )
    source_items_by_id = {item.id: item for item in source_items}
    for source_item in source_items:
        if source_item.product.owner_id != owner_id:
            raise QuotationConversionError("A quotation item references a product outside this tenant.")
        _validate_global_warehouse(source_item.warehouse_id)

    if not allow_edit or lines is None:
        lines = build_lines_from_items(source_items)
    if not lines:
        raise QuotationConversionError("Quotation has no valid items.")

    prepared: list[QuotationLine] = []
    seen_source_item_ids: set[int] = set()
    for line in lines:
        source_item = None
        if line.source_quotation_item_id is not None:
            source_item = source_items_by_id.get(line.source_quotation_item_id)
            if source_item is None:
                raise QuotationConversionError("An order line references an item from another quotation.")
            if source_item.product_id != line.product_id:
                raise QuotationConversionError("A quotation item cannot be linked to a different product.")
            if source_item.id in seen_source_item_ids:
                raise QuotationConversionError("A quotation item cannot be copied to multiple order lines.")
            seen_source_item_ids.add(source_item.id)

        product = Product.objects.filter(id=line.product_id, owner_id=owner_id).first()
        if not product:
            raise QuotationConversionError("All order products must belong to the quotation tenant.")
        qty = _decimal(line.qty, "Order quantity")
        rate = _decimal(line.rate, "Order rate")
        discount_percent = _decimal(line.discount_percent, "Discount percentage")
        discount = _decimal(line.discount_amount, "Discount amount")
        tax = _decimal(
            source_item.tax if source_item else line.tax_percent,
            "Tax percentage",
        )
        if qty <= Decimal("0.00"):
            raise QuotationConversionError("Order quantity must be greater than zero.")
        if rate < Decimal("0.00") or tax < Decimal("0.00") or discount < Decimal("0.00"):
            raise QuotationConversionError("Rate, tax and discount must be non-negative.")
        if discount_percent < Decimal("0.00") or discount_percent > Decimal("100.00"):
            raise QuotationConversionError("Discount percentage must be between 0 and 100.")
        if tax > Decimal("100.00"):
            raise QuotationConversionError("Tax percentage cannot exceed 100.")
        base = qty * rate
        if discount_percent > Decimal("0.00"):
            discount = (base * discount_percent / Decimal("100")).quantize(_CENT, rounding=ROUND_HALF_UP)
        if discount > base:
            raise QuotationConversionError("Line discount cannot exceed the line amount.")

        if source_item:
            source_product = source_item.product
            source_product_name = source_product.name
            source_description = source_product.description or ""
            source_unit = source_product.unit or ""
            source_discount = _decimal(source_item.discount, "Quotation discount")
            source_tax = _decimal(source_item.tax, "Quotation tax")
            source_line_total = _decimal(source_item.total, "Quotation line total")
            item_warehouse_id = source_item.warehouse_id or line.warehouse_id
        else:
            source_product_name = product.name
            source_description = product.description or ""
            source_unit = product.unit or ""
            source_discount = Decimal("0.00")
            source_tax = Decimal("0.00")
            source_line_total = Decimal("0.00")
            item_warehouse_id = line.warehouse_id

        item_warehouse_id = _validate_global_warehouse(
            item_warehouse_id or order_warehouse_id or quotation.warehouse_id
        )
        prepared.append(
            QuotationLine(
                product_id=product.id,
                qty=qty,
                rate=rate,
                tax_percent=tax,
                discount_amount=discount,
                warehouse_id=item_warehouse_id,
                source_quotation_item_id=source_item.id if source_item else None,
                description=source_description,
                unit=source_unit,
                source_line_total=source_line_total,
                source_product_name=source_product_name,
                source_discount_amount=source_discount,
                source_tax_percent=source_tax,
            )
        )

    if set(source_items_by_id) != seen_source_item_ids:
        raise QuotationConversionError("Every quotation item must be included in the order.")

    selected_warehouse_id = _validate_global_warehouse(
        order_warehouse_id if order_warehouse_id is not None else quotation.warehouse_id
    )
    if order_date is not None and timezone.is_naive(order_date):
        order_date = timezone.make_aware(order_date, timezone.get_current_timezone())

    order = Order.objects.create(
        owner=owner,
        party=quotation.party,
        warehouse_id=selected_warehouse_id,
        order_type="SALE",
        status="pending",
        order_source="Quotation",
        notes=(order_notes or f"From Quotation: {quotation.quotation_number}").strip(),
        quotation=quotation,
        tax_percent=Decimal("0.00"),
        bill_sundry=bill_sundry or [],
    )

    for line in prepared:
        product = Product.objects.get(id=line.product_id)
        OrderItem.objects.create(
            order=order,
            product_id=line.product_id,
            qty=line.qty,
            price=line.rate,
            tax_percent=line.tax_percent,
            discount_amount=line.discount_amount,
            warehouse_id=line.warehouse_id,
            source_quotation_item_id=line.source_quotation_item_id,
            raw_name=product.name,
            source_product_name=line.source_product_name,
            source_description=line.description,
            source_unit=line.unit,
            source_discount_amount=line.source_discount_amount,
            source_tax_percent=line.source_tax_percent,
            source_line_total=line.source_line_total,
        )

    order.save()
    if order_date is not None:
        Order.objects.filter(pk=order.pk).update(created_at=order_date)
        order.created_at = order_date

    from_status = quotation.status
    quotation.status = Quotation.Status.CONVERTED
    quotation.converted_order = order
    quotation.converted_at = timezone.now()
    quotation.converted_by = actor
    quotation.save(update_fields=["status", "converted_order", "converted_at", "converted_by"])
    add_audit_log(
        quotation=quotation,
        action="convert",
        from_status=from_status,
        to_status=Quotation.Status.CONVERTED,
        performed_by=actor,
        note=f"Order #{order.id} created",
    )
    return order


def convert_quotation_to_order(
    *,
    quotation_id: int,
    owner,
    actor,
    request=None,
    allow_edit: bool = True,
    lines: list[QuotationLine] | None = None,
    order_notes: str = "",
    order_warehouse_id: int | None = None,
    order_date: datetime | None = None,
    bill_sundry: list[dict] | None = None,
) -> Order:
    try:
        return _convert_quotation_to_order_atomic(
            quotation_id=quotation_id,
            owner=owner,
            actor=actor,
            request=request,
            allow_edit=allow_edit,
            lines=lines,
            order_notes=order_notes,
            order_warehouse_id=order_warehouse_id,
            order_date=order_date,
            bill_sundry=bill_sundry,
        )
    except IntegrityError:
        owner_id = getattr(owner, "id", None)
        existing = Order.objects.filter(quotation_id=quotation_id, owner_id=owner_id).first()
        if (
            existing
            and existing.party.owner_id == owner_id
            and existing.quotation.status == Quotation.Status.CONVERTED
            and existing.quotation.converted_order_id == existing.id
        ):
            return existing
        raise


def convert_quotation_to_order_now(*, quotation_id: int, performed_by=None, request=None) -> Order:
    """
    Admin-side conversion (no UI edit): immediately creates an Order + OrderItems and
    marks the quotation as Converted.
    """
    quotation = Quotation.objects.select_related("party").filter(id=quotation_id).first()
    if not quotation:
        raise QuotationConversionError("Quotation not found.")
    owner = getattr(quotation.party, "owner", None)
    if not owner:
        raise QuotationConversionError("Quotation has no owner.")
    return convert_quotation_to_order(
        quotation_id=quotation_id,
        owner=owner,
        actor=performed_by,
        request=request,
        allow_edit=False,
    )

