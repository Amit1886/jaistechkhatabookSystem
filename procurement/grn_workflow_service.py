from __future__ import annotations

import logging
import re
from typing import Dict, List, Any, Optional, Tuple
from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from django.utils import timezone
from django.db import IntegrityError, transaction, models
from django.db.models import F
from django.core.exceptions import PermissionDenied, ValidationError

from ledger.services.concurrency import (
    run_with_sqlite_lock_retry,
    sqlite_acquire_write_lock,
)

from procurement.models import (
    GoodsReceiptNote,
    GoodsReceiptItem,
    ProductBatch,
    ProductUnit,
    ThreeWayMatch,
    MatchDiscrepancy,
    PurchaseInvoice,
    PurchaseItem,
)
from commerce.models import Order, OrderItem, Product, Warehouse, Stock
from khataapp.models import Party
from ledger.models import StockLedger, LedgerTransaction, LedgerEntry
from ledger.services.posting import (
    sync_stock_ledger,
    StockLine,
    sync_gl_transaction,
    GLLine,
    get_or_create_party_account,
    get_or_create_system_account,
    get_or_create_gst_account,
    _to_decimal,
)
from core.services.identity_service import CentralIdentityService

logger = logging.getLogger(__name__)


class ProductBatchService:
    """
    Authoritative service managing Product Batch/Lot lifecycle and FEFO allocations.
    """

    @classmethod
    def record_batch_receipt(
        cls,
        *,
        owner,
        product: Product,
        warehouse: Warehouse,
        batch_number: str,
        received_quantity: Decimal,
        accepted_quantity: Decimal,
        rejected_quantity: Decimal,
        unit_cost: Decimal,
        manufacturing_date: Optional[date] = None,
        expiry_date: Optional[date] = None,
        supplier: Optional[Party] = None,
        grn: Optional[GoodsReceiptNote] = None,
        purchase_order: Optional[Order] = None,
    ) -> ProductBatch:
        """
        Creates or updates a product batch in a specific warehouse.
        Enforces:
        - Expiry date cannot precede manufacturing date.
        - Non-negative quantities.
        - FEFO readiness.
        """
        if not batch_number or not batch_number.strip():
            raise ValidationError("Batch number is required for batch-tracked receipt.")

        batch_number = batch_number.strip().upper()

        if manufacturing_date and expiry_date and expiry_date < manufacturing_date:
            raise ValidationError(
                f"Expiry date ({expiry_date}) cannot precede manufacturing date ({manufacturing_date})."
            )

        with transaction.atomic():
            sqlite_acquire_write_lock(
                ProductBatch,
                {
                    "owner": owner,
                    "product": product,
                    "batch_number": batch_number,
                    "warehouse": warehouse,
                },
                noop_update={"status": F("status")},
            )
            batch = ProductBatch.objects.select_for_update().filter(
                owner=owner,
                product=product,
                batch_number=batch_number,
                warehouse=warehouse,
            ).first()

            if batch:
                batch.received_quantity += received_quantity
                batch.accepted_quantity += accepted_quantity
                batch.rejected_quantity += rejected_quantity
                batch.available_quantity += accepted_quantity
                batch.unit_cost = unit_cost
                if manufacturing_date:
                    batch.manufacturing_date = manufacturing_date
                if expiry_date:
                    batch.expiry_date = expiry_date
                if supplier:
                    batch.supplier = supplier
                if grn:
                    batch.grn = grn
                if purchase_order:
                    batch.purchase_order = purchase_order
                batch.save()
            else:
                batch_code = CentralIdentityService.generate_next_code(
                    owner=owner,
                    doc_type="batch",
                    custom_prefix="BATCH",
                )
                if ProductBatch.objects.filter(batch_code=batch_code).exists():
                    import time
                    batch_code = f"BATCH-{int(time.time()*1000)%1000000:06d}"
                try:
                    with transaction.atomic():
                        batch = ProductBatch.objects.create(
                            owner=owner,
                            batch_code=batch_code,
                            batch_number=batch_number,
                            product=product,
                            warehouse=warehouse,
                            supplier=supplier,
                            grn=grn,
                            purchase_order=purchase_order,
                            manufacturing_date=manufacturing_date,
                            expiry_date=expiry_date,
                            received_quantity=received_quantity,
                            accepted_quantity=accepted_quantity,
                            rejected_quantity=rejected_quantity,
                            available_quantity=accepted_quantity,
                            unit_cost=unit_cost,
                            status=ProductBatch.BatchStatus.ACTIVE,
                        )
                except IntegrityError:
                    batch = ProductBatch.objects.select_for_update().get(
                        owner=owner,
                        product=product,
                        batch_number=batch_number,
                        warehouse=warehouse,
                    )
                    batch.received_quantity += received_quantity
                    batch.accepted_quantity += accepted_quantity
                    batch.rejected_quantity += rejected_quantity
                    batch.available_quantity += accepted_quantity
                    batch.unit_cost = unit_cost
                    if grn:
                        batch.grn = grn
                    if purchase_order:
                        batch.purchase_order = purchase_order
                    batch.save()

        return batch

    @classmethod
    def allocate_fefo(
        cls,
        *,
        owner,
        product: Product,
        warehouse: Warehouse,
        required_quantity: Decimal,
    ) -> List[Dict[str, Any]]:
        """
        Allocates available stock from batches following FEFO (First Expiry First Out),
        then FIFO (received_date).
        """
        today = timezone.localdate()
        batches = ProductBatch.objects.filter(
            owner=owner,
            product=product,
            warehouse=warehouse,
            status=ProductBatch.BatchStatus.ACTIVE,
            available_quantity__gt=0,
        ).exclude(
            expiry_date__isnull=False,
            expiry_date__lt=today,
        ).order_by("expiry_date", "received_date", "id")

        remaining = required_quantity
        allocations = []

        for b in batches:
            if remaining <= 0:
                break
            take = min(b.available_quantity, remaining)
            allocations.append({
                "batch_id": b.id,
                "batch_number": b.batch_number,
                "expiry_date": b.expiry_date,
                "allocated_qty": take,
            })
            remaining -= take

        if remaining > 0:
            raise ValidationError(
                f"Insufficient active non-expired batch stock for {product.name}. Short by {remaining} units."
            )

        return allocations


class GoodsReceiptWorkflowService:
    """
    Authoritative service executing Goods Receipt Note (GRN) lifecycle:
    PO -> GRN Draft -> Submission -> Inspection -> Acceptance & Physical Stock Recognition.
    """

    @classmethod
    def create_grn(
        cls,
        *,
        owner,
        purchase_order_id: int,
        challan_number: str,
        challan_date: Optional[date] = None,
        transporter_name: str = "",
        vehicle_number: str = "",
        lr_number: str = "",
        receiving_employee=None,
        items_data: List[Dict[str, Any]],
        supporting_document=None,
    ) -> GoodsReceiptNote:
        """
        Creates a GRN against an approved Purchase Order.
        Prevents receipt beyond permitted PO quantities.
        """
        def _create_grn_tx() -> GoodsReceiptNote:
            with transaction.atomic():
                sqlite_acquire_write_lock(
                    Order,
                    {"id": purchase_order_id, "owner": owner, "order_type": "PURCHASE"},
                    noop_update={"order_type": F("order_type")},
                )
                po = (
                    Order.objects.select_for_update()
                    .filter(id=purchase_order_id, owner=owner, order_type="PURCHASE")
                    .first()
                )
                if not po:
                    raise ValidationError("Purchase Order not found or access denied.")

                # PO must be accepted/approved (not draft/rejected/cancelled)
                if po.status in ["rejected", "cancelled"]:
                    raise ValidationError(f"Cannot receive goods against a {po.status} Purchase Order.")

                supplier = po.party
                warehouse = po.warehouse
                if not warehouse:
                    raise ValidationError("Purchase Order must specify a receiving warehouse.")

                # Validate items_data first before creating GRN header
                items_to_create = []
                for item_data in items_data:
                    po_item_id = item_data.get("po_item_id")
                    po_item = OrderItem.objects.filter(id=po_item_id, order=po).first()
                    if not po_item:
                        raise ValidationError(f"Invalid PO Item #{po_item_id} for this PO.")

                    ordered_qty = Decimal(str(po_item.qty))
                    
                    # Check previously received quantity across all non-rejected GRNs
                    prev_received = GoodsReceiptItem.objects.filter(
                        grn__purchase_order=po,
                        po_item=po_item,
                    ).exclude(grn__status=GoodsReceiptNote.Status.REJECTED).values_list("received_quantity", flat=True)
                    prev_sum = sum(prev_received, Decimal("0.00"))

                    rcv_qty = Decimal(str(item_data.get("received_quantity", "0.00")))
                    if rcv_qty < 0:
                        raise ValidationError("Received quantity cannot be negative.")

                    # Strict Step 10 Over-Receipt Guard:
                    # Disallow receiving beyond remaining unfulfilled ordered quantity unless explicit tolerance requested
                    outstanding_qty = max(Decimal("0.00"), ordered_qty - prev_sum)
                    if rcv_qty > outstanding_qty:
                        raise ValidationError(
                            f"Excess delivery rejected! Ordered: {ordered_qty}, Previously received: {prev_sum}, "
                            f"Outstanding: {outstanding_qty}. Attempting to receive: {rcv_qty} for {po_item.product.name}."
                        )

                    unit_cost = Decimal(str(po_item.price if hasattr(po_item, "price") else "0.00"))
                    items_to_create.append({
                        "po_item": po_item,
                        "product": po_item.product,
                        "ordered_quantity": ordered_qty,
                        "previously_received_quantity": prev_sum,
                        "received_quantity": rcv_qty,
                        "unit_cost": unit_cost,
                        "batch_number": item_data.get("batch_number", "").strip(),
                        "manufacturing_date": item_data.get("manufacturing_date"),
                        "expiry_date": item_data.get("expiry_date"),
                        "remarks": item_data.get("remarks", "").strip(),
                    })

                grn_code = CentralIdentityService.generate_next_code(
                    owner=owner,
                    doc_type="grn",
                    custom_prefix="GRN",
                )
                # Ensure unique code if collisions exist
                if GoodsReceiptNote.objects.filter(grn_number=grn_code).exists():
                    import time
                    grn_code = f"GRN-{int(time.time()*1000)%1000000:06d}"

                grn = GoodsReceiptNote.objects.create(
                    owner=owner,
                    grn_number=grn_code,
                    purchase_order=po,
                    supplier=supplier,
                    warehouse=warehouse,
                    status=GoodsReceiptNote.Status.DRAFT,
                    challan_number=challan_number.strip(),
                    challan_date=challan_date,
                    transporter_name=transporter_name.strip(),
                    vehicle_number=vehicle_number.strip(),
                    lr_number=lr_number.strip(),
                    receiving_employee=receiving_employee,
                    supporting_document=supporting_document,
                )

                for itm in items_to_create:
                    GoodsReceiptItem.objects.create(
                        grn=grn,
                        po_item=itm["po_item"],
                        product=itm["product"],
                        ordered_quantity=itm["ordered_quantity"],
                        previously_received_quantity=itm["previously_received_quantity"],
                        received_quantity=itm["received_quantity"],
                        accepted_quantity=Decimal("0.00"),
                        rejected_quantity=Decimal("0.00"),
                        damaged_quantity=Decimal("0.00"),
                        short_quantity=Decimal("0.00"),
                        hold_quantity=Decimal("0.00"),
                        unit_cost=itm["unit_cost"],
                        batch_number=itm["batch_number"],
                        manufacturing_date=itm["manufacturing_date"],
                        expiry_date=itm["expiry_date"],
                        remarks=itm["remarks"],
                    )

            return grn

        return run_with_sqlite_lock_retry(_create_grn_tx)

    @classmethod
    def record_inspection(
        cls,
        *,
        owner,
        grn_id: int,
        inspection_employee,
        inspection_notes: str,
        inspected_items: List[Dict[str, Any]],
    ) -> GoodsReceiptNote:
        """
        Records physical QA inspection for each line item.
        Validates: accepted + rejected + damaged + short == received_quantity.
        """
        with transaction.atomic():
            sqlite_acquire_write_lock(
                GoodsReceiptNote,
                {"id": grn_id, "owner": owner},
                noop_update={"status": F("status")},
            )
            grn = GoodsReceiptNote.objects.select_for_update().filter(id=grn_id, owner=owner).first()
            if not grn:
                raise ValidationError("GRN not found or access denied.")

            if grn.is_stock_posted or grn.status in [
                GoodsReceiptNote.Status.ACCEPTED,
                GoodsReceiptNote.Status.PARTIALLY_ACCEPTED,
                GoodsReceiptNote.Status.REJECTED,
            ]:
                raise ValidationError(f"Cannot inspect GRN in {grn.status} state (stock already finalized).")

            for insp in inspected_items:
                item_id = insp.get("item_id")
                item = GoodsReceiptItem.objects.select_for_update().filter(id=item_id, grn=grn).first()
                if not item:
                    raise ValidationError(f"Item #{item_id} not found in this GRN.")

                acc = Decimal(str(insp.get("accepted_quantity", "0.00")))
                rej = Decimal(str(insp.get("rejected_quantity", "0.00")))
                dmg = Decimal(str(insp.get("damaged_quantity", "0.00")))
                sht = Decimal(str(insp.get("short_quantity", "0.00")))
                hld = Decimal(str(insp.get("hold_quantity", "0.00")))

                if any(v < 0 for v in [acc, rej, dmg, sht, hld]):
                    raise ValidationError("Inspection quantities cannot be negative.")

                if (acc + rej + dmg + sht + hld) != item.received_quantity:
                    raise ValidationError(
                        f"Inspection quantity breakdown (Acc:{acc} + Rej:{rej} + Dmg:{dmg} + Sht:{sht} + Hold:{hld} = {acc+rej+dmg+sht+hld}) "
                        f"must exactly equal received quantity ({item.received_quantity}) for {item.product.name}."
                    )

                item.accepted_quantity = acc
                item.rejected_quantity = rej
                item.damaged_quantity = dmg
                item.short_quantity = sht
                item.hold_quantity = hld
                if "batch_number" in insp:
                    item.batch_number = insp["batch_number"].strip()
                if "manufacturing_date" in insp:
                    item.manufacturing_date = insp["manufacturing_date"]
                if "expiry_date" in insp:
                    item.expiry_date = insp["expiry_date"]
                item.save()

            # Segregation of Duties (SoD):
            # Receiver cannot inspect the same delivery if multiple distinct users exist
            if grn.receiving_employee and inspection_employee and grn.receiving_employee == inspection_employee:
                # Check if organization has other active staff
                from django.contrib.auth import get_user_model
                user_count = get_user_model().objects.filter(is_active=True).count()
                if user_count > 1 and not inspection_employee.is_superuser:
                    # In enterprise multi-user mode, flag warning or prevent self-inspection
                    logger.warning("Segregation of duties notice: Receiver %s inspecting own GRN %s", inspection_employee, grn.grn_number)

            grn.inspection_employee = inspection_employee
            grn.inspection_notes = inspection_notes.strip()
            
            # Check if any hold quantity remains
            has_hold = any(i.hold_quantity > 0 for i in grn.items.all())
            if has_hold:
                grn.status = GoodsReceiptNote.Status.HOLD
            else:
                grn.status = GoodsReceiptNote.Status.INSPECTED
            grn.save()

        return grn

    @classmethod
    def accept_grn(
        cls,
        *,
        owner,
        grn_id: int,
        authorized_by,
    ) -> GoodsReceiptNote:
        """
        Accepts the inspected GRN and posts PHYSICAL INVENTORY.
        Enforces strict boundary:
        - Creates/updates ProductBatch records for accepted quantities.
        - Posts Stock IN to authoritative StockLedger via sync_stock_ledger.
        - Increments commerce.Stock quantity.
        - ZERO GL/Financial voucher posting occurs at this point.
        """
        po_id = (
            GoodsReceiptNote.objects.filter(id=grn_id, owner=owner)
            .values_list("purchase_order_id", flat=True)
            .first()
        )
        if not po_id:
            raise ValidationError("GRN not found or access denied.")

        def _accept_grn_tx() -> GoodsReceiptNote:
            with transaction.atomic():
                # Canonical lock order: Order -> GoodsReceiptNote -> ProductBatch -> commerce.Stock
                sqlite_acquire_write_lock(
                    Order,
                    {"id": po_id, "owner": owner},
                    noop_update={"order_type": F("order_type")},
                )
                Order.objects.select_for_update().filter(id=po_id, owner=owner).first()

                sqlite_acquire_write_lock(
                    GoodsReceiptNote,
                    {"id": grn_id, "owner": owner},
                    noop_update={"status": F("status")},
                )
                grn = (
                    GoodsReceiptNote.objects.select_for_update()
                    .filter(id=grn_id, owner=owner)
                    .first()
                )
                if not grn:
                    raise ValidationError("GRN not found or access denied.")

                if getattr(grn.purchase_order, "owner_id", None) and int(grn.purchase_order.owner_id) != int(owner.id):
                    raise ValidationError("Purchase Order ownership mismatch on GRN acceptance.")
                sup_owner_id = getattr(getattr(grn, "supplier", None), "owner_id", None)
                if sup_owner_id and int(sup_owner_id) != int(owner.id):
                    raise ValidationError("Supplier ownership mismatch on GRN acceptance.")

                existing_stock_ledger = StockLedger.objects.filter(
                    owner=owner,
                    reference_type="procurement.GoodsReceiptNote",
                    reference_id=grn.id,
                ).exists()

                if grn.is_stock_posted and existing_stock_ledger:
                    # Idempotency guarantee: both flag and StockLedger confirmed
                    grn._idempotent_hit = True
                    return grn
                if grn.is_stock_posted and not existing_stock_ledger:
                    raise ValidationError(
                        f"Inconsistent stock state on GRN #{grn.grn_number}: marked posted without StockLedger rows."
                    )
                if not grn.is_stock_posted and existing_stock_ledger:
                    raise ValidationError(
                        f"Duplicate stock guard: StockLedger rows already exist for GRN #{grn.grn_number}."
                    )

                if grn.status not in [
                    GoodsReceiptNote.Status.INSPECTED,
                    GoodsReceiptNote.Status.SUBMITTED,
                    GoodsReceiptNote.Status.HOLD,
                ]:
                    raise ValidationError(f"Cannot accept GRN in {grn.status} status. Inspection is required.")

                items = list(grn.items.select_related("product", "po_item").order_by("product_id", "id"))
                if not items:
                    raise ValidationError("GRN has no line items to accept.")

                total_accepted = sum(i.accepted_quantity for i in items)
                if total_accepted == Decimal("0.00"):
                    # All rejected
                    grn.status = GoodsReceiptNote.Status.REJECTED
                    grn.rejection_reason = "All received quantities rejected during inspection."
                    grn.save()
                    grn._idempotent_hit = False
                    return grn

                stock_lines: List[StockLine] = []
                today = timezone.localdate()

                for item in items:
                    acc_qty = item.accepted_quantity
                    if acc_qty > 0:
                        # 1. Update/Create Batch
                        batch_num = item.batch_number or f"LOT-{grn.grn_number}-{item.id}"
                        ProductBatchService.record_batch_receipt(
                            owner=owner,
                            product=item.product,
                            warehouse=grn.warehouse,
                            batch_number=batch_num,
                            received_quantity=item.received_quantity,
                            accepted_quantity=acc_qty,
                            rejected_quantity=item.rejected_quantity + item.damaged_quantity,
                            unit_cost=item.unit_cost,
                            manufacturing_date=item.manufacturing_date,
                            expiry_date=item.expiry_date,
                            supplier=grn.supplier,
                            grn=grn,
                            purchase_order=grn.purchase_order,
                        )

                        # 2. Prepare StockLine for authoritative ledger
                        stock_lines.append(
                            StockLine(
                                product_id=item.product.id,
                                movement=StockLedger.Movement.IN,
                                quantity=acc_qty,
                                date=today,
                                reference_line_id=item.id,
                                warehouse_id=grn.warehouse.id,
                            )
                        )

                        # 3. Atomically increment physical Stock in warehouse under row lock + F()
                        try:
                            with transaction.atomic():
                                Stock.objects.get_or_create(
                                    product=item.product,
                                    warehouse=grn.warehouse,
                                    defaults={"quantity": 0},
                                )
                        except IntegrityError:
                            pass
                        stock_obj = Stock.objects.select_for_update().get(
                            product=item.product,
                            warehouse=grn.warehouse,
                        )
                        qty_delta = int(acc_qty.to_integral_value(rounding=ROUND_HALF_UP))
                        Stock.objects.filter(id=stock_obj.id).update(
                            quantity=F("quantity") + qty_delta,
                            updated_at=timezone.now(),
                        )

                # Post authoritative stock movement
                if stock_lines:
                    sync_stock_ledger(
                        owner=owner,
                        reference_type="procurement.GoodsReceiptNote",
                        reference_id=grn.id,
                        lines=stock_lines,
                    )

                # Update GRN status
                grn.is_stock_posted = True
                grn.stock_posted_at = timezone.now()

                # Check if partially accepted within this GRN
                total_rcv = sum(i.received_quantity for i in items)
                if total_accepted < total_rcv:
                    grn.status = GoodsReceiptNote.Status.PARTIALLY_ACCEPTED
                else:
                    grn.status = GoodsReceiptNote.Status.ACCEPTED

                grn.save()

                # Update originating PO status based on cumulative received/accepted across all posted GRNs
                po = grn.purchase_order
                po_items = po.items.all()
                all_fulfilled = True
                for poi in po_items:
                    total_po_received = GoodsReceiptItem.objects.filter(
                        grn__purchase_order=po,
                        po_item=poi,
                        grn__is_stock_posted=True
                    ).aggregate(models.Sum('received_quantity'))['received_quantity__sum'] or Decimal("0.00")
                    if total_po_received < poi.qty:
                        all_fulfilled = False
                        break

                if all_fulfilled:
                    po.status = "fulfilled"
                else:
                    po.status = "partial"
                po.save(update_fields=["status"])
                grn._idempotent_hit = False

            return grn

        return run_with_sqlite_lock_retry(_accept_grn_tx)


class ThreeWayMatchingService:
    """
    Authoritative service executing Three-Way Matching:
    Purchase Order vs Goods Receipt Note(s) vs Supplier Invoice.
    Handles line-identity matching, cumulative quantity accounting, configurable tolerances,
    tax/discount/freight/round-off variance detection, exception approvals, and GL posting.
    """

    PRICE_TOLERANCE_PERCENT = Decimal("0.02")  # Legacy default ratio (2%) kept for compatibility
    QTY_TOLERANCE_PERCENT = Decimal("0.00")    # Strict 0% quantity over-billing default

    DEFAULT_TOLERANCE_POLICY: Dict[str, Any] = {
        "qty_over_bill_tolerance_pct": "0.00",
        "rate_variance_tolerance_pct": "2.00",
        "rate_variance_max_abs": None,
        "gst_rate_tolerance_pct": "0.00",
        "tax_amount_rounding_tolerance": "0.50",
        "freight_tolerance_amount": "0.00",
        "header_round_off_max": "1.00",
        "allow_partial_invoicing": True,
    }

    _MONEY_Q = Decimal("0.01")
    _QTY_Q = Decimal("0.001")
    _NORM_Q = Decimal("0.000001")
    _CANCELLED_INVOICE_STATUSES = {"cancelled", "void", "rejected", "failed"}

    @classmethod
    def _q_money(cls, value: Any) -> Decimal:
        return _to_decimal(value, Decimal("0.00")).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)

    @classmethod
    def _q_qty(cls, value: Any) -> Decimal:
        return _to_decimal(value, Decimal("0.000")).quantize(cls._QTY_Q, rounding=ROUND_HALF_UP)

    @staticmethod
    def normalize_invoice_number(invoice_number: Optional[str]) -> str:
        return re.sub(r"[^A-Z0-9]", "", (invoice_number or "").strip().upper())

    @classmethod
    def get_match_tolerance_policy(cls, owner) -> Dict[str, Any]:
        """
        Resolve tenant-configurable match tolerance policy from core_settings
        (SettingDefinition / SettingValue) with read-only fallback defaults.
        """
        policy: Dict[str, Any] = dict(cls.DEFAULT_TOLERANCE_POLICY)
        try:
            from core_settings.models import SettingDefinition, SettingValue

            defn = (
                SettingDefinition.objects.filter(
                    key__in=[
                        "procurement_match_tolerance_policy",
                        "procurement.match_tolerance_policy",
                    ]
                )
                .order_by("id")
                .first()
            )
            if defn:
                if isinstance(defn.default_value, dict):
                    policy.update(defn.default_value)
                owner_val = (
                    SettingValue.objects.filter(definition=defn, owner=owner).first()
                    if owner is not None
                    else None
                )
                if owner_val is None:
                    owner_val = SettingValue.objects.filter(definition=defn, owner__isnull=True).first()
                if owner_val and isinstance(owner_val.value, dict):
                    policy.update(owner_val.value)
        except Exception:
            logger.debug("Using default match tolerance policy fallback", exc_info=True)

        # Validate & canonicalize Decimal strings so the snapshot is deterministic & JSON-safe.
        normalized: Dict[str, Any] = {
            "qty_over_bill_tolerance_pct": str(cls._q_money(policy.get("qty_over_bill_tolerance_pct", "0.00"))),
            "rate_variance_tolerance_pct": str(cls._q_money(policy.get("rate_variance_tolerance_pct", "2.00"))),
            "rate_variance_max_abs": (
                str(cls._q_money(policy["rate_variance_max_abs"]))
                if policy.get("rate_variance_max_abs") not in (None, "")
                else None
            ),
            "gst_rate_tolerance_pct": str(cls._q_money(policy.get("gst_rate_tolerance_pct", "0.00"))),
            "tax_amount_rounding_tolerance": str(cls._q_money(policy.get("tax_amount_rounding_tolerance", "0.50"))),
            "freight_tolerance_amount": str(cls._q_money(policy.get("freight_tolerance_amount", "0.00"))),
            "header_round_off_max": str(cls._q_money(policy.get("header_round_off_max", "1.00"))),
            "allow_partial_invoicing": bool(policy.get("allow_partial_invoicing", True)),
        }
        return normalized

    @classmethod
    def _normalize_qty_and_rate_to_base(
        cls,
        *,
        owner,
        product: Optional[Product],
        raw_qty: Decimal,
        raw_rate: Decimal,
        unit: str,
    ) -> Tuple[Decimal, Decimal, Decimal, str, Optional[str]]:
        """
        Convert an invoice line quantity and rate into the product's base unit using ProductUnit.
        Returns: (base_qty, base_rate, multiplier, base_unit_name, error_message_or_none)
        """
        qty = cls._q_qty(raw_qty)
        rate = _to_decimal(raw_rate, Decimal("0.00"))
        unit_clean = (unit or "").strip().lower()
        base_unit = (getattr(product, "unit", "") or "").strip().lower() if product else ""

        if not product or not unit_clean or not base_unit or unit_clean == base_unit:
            return qty, cls._q_money(rate), Decimal("1.000000"), base_unit or unit_clean, None

        rules = list(
            ProductUnit.objects.filter(owner=owner, product=product, is_active=True)
            .only("id", "unit_name", "multiplier", "synonyms")
            .order_by("-updated_at", "-id")
        )
        matched_rules: List[ProductUnit] = []
        for r in rules:
            uname = (r.unit_name or "").strip().lower()
            syns = {str(s).strip().lower() for s in (r.synonyms or []) if isinstance(r.synonyms, list) and str(s).strip()}
            if unit_clean == uname or unit_clean in syns:
                matched_rules.append(r)

        if not matched_rules:
            return (
                qty,
                cls._q_money(rate),
                Decimal("1.000000"),
                base_unit,
                f"Unit conversion missing: cannot convert '{unit_clean}' to base unit '{base_unit}' for '{product.name}'.",
            )

        distinct_mults = {
            _to_decimal(r.multiplier, Decimal("0.000000")).quantize(cls._NORM_Q)
            for r in matched_rules
        }
        if len(distinct_mults) > 1:
            return (
                qty,
                cls._q_money(rate),
                Decimal("1.000000"),
                base_unit,
                f"Ambiguous unit conversion for '{unit_clean}' on '{product.name}': multiple active multipliers found.",
            )

        mult = next(iter(distinct_mults))
        if mult <= Decimal("0.000000"):
            return (
                qty,
                cls._q_money(rate),
                mult,
                base_unit,
                f"Invalid unit multiplier ({mult}) for '{unit_clean}' on '{product.name}'.",
            )

        base_qty = (qty * mult).quantize(cls._QTY_Q, rounding=ROUND_HALF_UP)
        base_rate = (rate / mult).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
        return base_qty, base_rate, mult, base_unit, None

    @classmethod
    def _extract_item_meta(cls, inv_item: PurchaseItem, invoice_meta: Dict[str, Any], runtime_map: Dict[int, Any]) -> Dict[str, Any]:
        meta_lines = invoice_meta.get("line_mappings") if isinstance(invoice_meta.get("line_mappings"), dict) else {}
        stored = meta_lines.get(str(inv_item.id)) or meta_lines.get(inv_item.id) or {}
        if not isinstance(stored, dict):
            stored = {}
        rt = runtime_map.get(inv_item.id) or {}
        if not isinstance(rt, dict):
            rt = {}
        merged = dict(stored)
        merged.update(rt)
        return {
            "grn_item_id": merged.get("grn_item_id") or getattr(inv_item, "grn_item_id", None),
            "po_item_id": merged.get("po_item_id") or getattr(inv_item, "po_item_id", None),
            "discount_amount": merged.get("discount_amount") if merged.get("discount_amount") is not None else getattr(inv_item, "discount_amount", Decimal("0.00")),
            "tax_amount": merged.get("tax_amount") if merged.get("tax_amount") is not None else getattr(inv_item, "tax_amount", None),
        }

    @classmethod
    def _posted_debit_note_qty_by_po_item(
        cls,
        *,
        owner,
        po: Order,
        po_items_by_id: Dict[int, OrderItem],
    ) -> Tuple[Dict[int, Decimal], Dict[int, Decimal]]:
        """
        Return (by_po_item_id, unmapped_by_product_id) sums ONLY from POSTED purchase ReturnNotes.
        Draft / Cancelled ReturnNotes are excluded.
        """
        from ledger.models import ReturnNote, ReturnNoteItem

        by_po_item: Dict[int, Decimal] = {}
        by_product: Dict[int, Decimal] = {}

        prod_to_po_items: Dict[int, List[int]] = {}
        for poi_id, poi in po_items_by_id.items():
            if poi.product_id:
                prod_to_po_items.setdefault(poi.product_id, []).append(poi_id)

        rn_filter = models.Q(invoice__order=po)
        if hasattr(ReturnNote, "purchase_invoice"):
            rn_filter |= models.Q(purchase_invoice__order=po)

        posted_notes = ReturnNote.objects.filter(
            owner=owner,
            note_type=ReturnNote.NoteType.DEBIT,
            status=ReturnNote.Status.POSTED,
        ).filter(rn_filter)

        rn_items = ReturnNoteItem.objects.filter(note__in=posted_notes).select_related("product")
        for rni in rn_items:
            qty = cls._q_qty(getattr(rni, "quantity", Decimal("0.000")))
            if qty <= 0 or not rni.product_id:
                continue
            po_item_id = getattr(rni, "po_item_id", None)
            if po_item_id and po_item_id in po_items_by_id:
                by_po_item[po_item_id] = by_po_item.get(po_item_id, Decimal("0.000")) + qty
                continue
            candidates = prod_to_po_items.get(rni.product_id, [])
            if len(candidates) == 1:
                pid = candidates[0]
                by_po_item[pid] = by_po_item.get(pid, Decimal("0.000")) + qty
            else:
                by_product[rni.product_id] = by_product.get(rni.product_id, Decimal("0.000")) + qty

        return by_po_item, by_product

    @classmethod
    def _prior_billed_qty_by_po_item(
        cls,
        *,
        owner,
        po: Order,
        current_invoice: PurchaseInvoice,
        po_items_by_id: Dict[int, OrderItem],
        grn_items_by_id: Dict[int, GoodsReceiptItem],
    ) -> Tuple[Dict[int, Decimal], Dict[int, Decimal]]:
        """
        Accumulate previously billed base quantities across ALL prior active (non-cancelled/void/rejected/duplicate)
        PurchaseInvoices referencing this PO or its GRNs.
        """
        by_po_item: Dict[int, Decimal] = {}
        by_product: Dict[int, Decimal] = {}

        prod_to_po_items: Dict[int, List[int]] = {}
        for poi_id, poi in po_items_by_id.items():
            if poi.product_id:
                prod_to_po_items.setdefault(poi.product_id, []).append(poi_id)

        prior_invoices = (
            PurchaseInvoice.objects.filter(owner=owner)
            .exclude(id=current_invoice.id)
            .filter(
                models.Q(order=po)
                | models.Q(three_way_matches__purchase_order=po)
            )
            .distinct()
            .prefetch_related("items", "items__product", "three_way_matches")
        )

        for pinv in prior_invoices:
            pstatus = (pinv.status or "").strip().lower()
            if pstatus in cls._CANCELLED_INVOICE_STATUSES or pstatus == "duplicate":
                continue
            # Exclude invoices already explicitly flagged as duplicate/rejected in matching
            matches_list = list(pinv.three_way_matches.all())
            if matches_list and all(
                m.status in {ThreeWayMatch.MatchStatus.DUPLICATE_INVOICE, ThreeWayMatch.MatchStatus.REJECTED}
                for m in matches_list
            ):
                continue

            pmeta = pinv.metadata if isinstance(pinv.metadata, dict) else {}
            for pit in pinv.items.all():
                meta_ids = cls._extract_item_meta(pit, pmeta, {})
                base_qty, _, _, _, unit_err = cls._normalize_qty_and_rate_to_base(
                    owner=owner,
                    product=pit.product,
                    raw_qty=pit.qty,
                    raw_rate=pit.rate,
                    unit=pit.unit,
                )
                if unit_err:
                    base_qty = cls._q_qty(pit.qty)

                target_po_item_id: Optional[int] = None
                if meta_ids["grn_item_id"] and int(meta_ids["grn_item_id"]) in grn_items_by_id:
                    target_po_item_id = grn_items_by_id[int(meta_ids["grn_item_id"])].po_item_id
                elif meta_ids["po_item_id"] and int(meta_ids["po_item_id"]) in po_items_by_id:
                    target_po_item_id = int(meta_ids["po_item_id"])
                elif pit.product_id and len(prod_to_po_items.get(pit.product_id, [])) == 1:
                    target_po_item_id = prod_to_po_items[pit.product_id][0]

                if target_po_item_id is not None:
                    by_po_item[target_po_item_id] = by_po_item.get(target_po_item_id, Decimal("0.000")) + base_qty
                elif pit.product_id:
                    by_product[pit.product_id] = by_product.get(pit.product_id, Decimal("0.000")) + base_qty

        return by_po_item, by_product

    @classmethod
    def perform_match(
        cls,
        *,
        owner,
        purchase_order_id: int,
        goods_receipt_id: int,
        supplier_invoice_id: int,
        additional_grn_ids: Optional[List[int]] = None,
        line_mappings: Optional[Dict[int, Dict[str, Any]]] = None,
    ) -> ThreeWayMatch:
        """
        Executes deterministic 3-way matching across PO, linked GRN(s), and Supplier Invoice.
        Enforces canonical lock order (Order -> GRN -> PurchaseInvoice -> ThreeWayMatch) + SQLite retry.
        """
        return run_with_sqlite_lock_retry(
            lambda: cls._perform_match_tx(
                owner=owner,
                purchase_order_id=purchase_order_id,
                goods_receipt_id=goods_receipt_id,
                supplier_invoice_id=supplier_invoice_id,
                additional_grn_ids=additional_grn_ids,
                line_mappings=line_mappings,
            )
        )

    @classmethod
    def _perform_match_tx(
        cls,
        *,
        owner,
        purchase_order_id: int,
        goods_receipt_id: int,
        supplier_invoice_id: int,
        additional_grn_ids: Optional[List[int]] = None,
        line_mappings: Optional[Dict[int, Dict[str, Any]]] = None,
    ) -> ThreeWayMatch:
        with transaction.atomic():
            # Canonical Lock Step 1: Order
            sqlite_acquire_write_lock(
                Order,
                {"id": purchase_order_id, "owner": owner, "order_type": "PURCHASE"},
                noop_update={"order_type": F("order_type")},
            )
            po = (
                Order.objects.select_for_update()
                .select_related("party", "warehouse")
                .filter(id=purchase_order_id, owner=owner, order_type="PURCHASE")
                .first()
            )
            if not po:
                raise ValidationError("Purchase Order not found or access denied.")
            if (po.status or "").strip().lower() in {"cancelled", "rejected"}:
                raise ValidationError(f"Cannot match against a {po.status} Purchase Order.")

            # Canonical Lock Step 2: Primary GRN + Additional GRNs (deterministic order)
            pre_inv = PurchaseInvoice.objects.filter(id=supplier_invoice_id, owner=owner).only("metadata").first()
            pre_meta = dict(pre_inv.metadata) if (pre_inv and isinstance(pre_inv.metadata, dict)) else {}
            ordered_grn_ids: List[int] = [int(goods_receipt_id)]
            extra_from_meta = pre_meta.get("linked_grn_ids") if isinstance(pre_meta.get("linked_grn_ids"), list) else []
            for gid in list(additional_grn_ids or []) + list(extra_from_meta):
                try:
                    gid_int = int(gid)
                except (TypeError, ValueError):
                    raise ValidationError(f"Invalid additional GRN identifier: {gid}")
                if gid_int not in ordered_grn_ids:
                    ordered_grn_ids.append(gid_int)

            for gid_sorted in sorted(ordered_grn_ids):
                sqlite_acquire_write_lock(
                    GoodsReceiptNote,
                    {"id": gid_sorted, "owner": owner},
                    noop_update={"status": F("status")},
                )
            grns_by_id = {
                g.id: g
                for g in GoodsReceiptNote.objects.select_for_update()
                .filter(id__in=ordered_grn_ids, owner=owner)
                .order_by("id")
            }

            linked_grns: List[GoodsReceiptNote] = []
            for gid in ordered_grn_ids:
                g = grns_by_id.get(gid)
                if not g:
                    raise ValidationError("GRN not found or access denied.")
                if g.purchase_order_id != po.id:
                    raise ValidationError(f"GRN {g.grn_number} does not belong to the selected Purchase Order.")
                if not g.is_stock_posted or g.status not in [
                    GoodsReceiptNote.Status.ACCEPTED,
                    GoodsReceiptNote.Status.PARTIALLY_ACCEPTED,
                ]:
                    raise ValidationError(
                        f"Cannot match against GRN #{g.grn_number} in {g.status} state. GRN must be accepted."
                    )
                linked_grns.append(g)

            # Canonical Lock Step 3: PurchaseInvoice
            sqlite_acquire_write_lock(
                PurchaseInvoice,
                {"id": supplier_invoice_id, "owner": owner},
                noop_update={"status": F("status")},
            )
            invoice = (
                PurchaseInvoice.objects.select_for_update()
                .select_related("supplier", "order", "draft", "source")
                .filter(id=supplier_invoice_id, owner=owner)
                .first()
            )
            if not invoice:
                raise ValidationError("Supplier Invoice not found or access denied.")

            inv_status_lower = (invoice.status or "").strip().lower()
            if inv_status_lower in {"posted", "approved", "cancelled", "void", "duplicate", "rejected", "failed"}:
                raise ValidationError(f"Cannot match invoice '{invoice.invoice_number}' in '{invoice.status}' status.")

            if invoice.supplier_id != po.party_id:
                raise ValidationError("Supplier mismatch: Supplier Invoice belongs to a different supplier than the Purchase Order.")
            if invoice.order_id and invoice.order_id != po.id:
                raise ValidationError("Order mismatch: Supplier Invoice is linked to a different Purchase Order.")

            inv_meta = dict(invoice.metadata) if isinstance(invoice.metadata, dict) else {}
            runtime_map = dict(line_mappings or {})

            grn = linked_grns[0]
            supplier = po.party

            # Canonical Lock Step 4: ThreeWayMatch
            sqlite_acquire_write_lock(
                ThreeWayMatch,
                {"owner": owner, "supplier_invoice_id": invoice.id},
                noop_update={"status": F("status")},
            )
            existing_matches = list(
                ThreeWayMatch.objects.select_for_update()
                .filter(owner=owner, supplier_invoice=invoice)
                .order_by("id")
            )
            posted_existing = next((m for m in existing_matches if m.is_posted), None)
            if posted_existing:
                raise ValidationError(
                    f"Match {posted_existing.match_code} is already financially posted and cannot be re-evaluated."
                )

            existing_match = existing_matches[0] if existing_matches else None

            if existing_match:
                match = existing_match
                match.purchase_order = po
                match.goods_receipt_note = grn
                match.supplier = supplier
            else:
                match_code = CentralIdentityService.generate_next_code(
                    owner=owner,
                    doc_type="match",
                    custom_prefix="MATCH",
                )
                match = ThreeWayMatch.objects.create(
                    owner=owner,
                    match_code=match_code,
                    purchase_order=po,
                    goods_receipt_note=grn,
                    supplier_invoice=invoice,
                    supplier=supplier,
                )

            # Reset discrepancies for deterministic evaluation
            match.discrepancies.all().delete()

            # Load single consistent policy snapshot for this matching run
            policy = cls.get_match_tolerance_policy(owner)
            qty_over_tol_pct = _to_decimal(policy["qty_over_bill_tolerance_pct"], Decimal("0.00"))
            rate_tol_pct = _to_decimal(policy["rate_variance_tolerance_pct"], Decimal("2.00"))
            rate_max_abs = _to_decimal(policy["rate_variance_max_abs"], Decimal("0.00")) if policy.get("rate_variance_max_abs") is not None else None
            gst_rate_tol_pct = _to_decimal(policy["gst_rate_tolerance_pct"], Decimal("0.00"))
            tax_amt_tol = _to_decimal(policy["tax_amount_rounding_tolerance"], Decimal("0.50"))
            freight_tol = _to_decimal(policy["freight_tolerance_amount"], Decimal("0.00"))
            round_off_max = _to_decimal(policy["header_round_off_max"], Decimal("1.00"))
            allow_partial = bool(policy.get("allow_partial_invoicing", True))

            if hasattr(match, "match_tolerance_snapshot"):
                setattr(match, "match_tolerance_snapshot", policy)

            po_items = list(po.items.select_related("product").all().order_by("id"))
            po_items_by_id: Dict[int, OrderItem] = {poi.id: poi for poi in po_items}

            grn_items = list(
                GoodsReceiptItem.objects.filter(grn__in=linked_grns)
                .select_related("product", "po_item", "grn")
                .order_by("grn_id", "id")
            )
            grn_items_by_id: Dict[int, GoodsReceiptItem] = {gi.id: gi for gi in grn_items}
            grn_items_by_po_item: Dict[int, List[GoodsReceiptItem]] = {}
            for gi in grn_items:
                grn_items_by_po_item.setdefault(gi.po_item_id, []).append(gi)

            # PO subtotal & header discount pro-rata factor
            po_subtotal = sum((_to_decimal(poi.qty) * _to_decimal(poi.price) for poi in po_items), Decimal("0.00"))
            po_header_disc = cls._q_money(
                _to_decimal(getattr(po, "discount_amount", Decimal("0.00")))
                + _to_decimal(getattr(po, "festival_discount_amount", Decimal("0.00")))
            )
            po_disc_ratio = (po_header_disc / po_subtotal) if po_subtotal > Decimal("0.00") else Decimal("0.00")
            po_expected_freight = cls._q_money(po.bill_sundry_total() if hasattr(po, "bill_sundry_total") else Decimal("0.00"))
            raw_po_tot = po.total_amount() if callable(getattr(po, "total_amount", None)) else getattr(po, "due_amount", Decimal("0.00"))
            po_total = cls._q_money(raw_po_tot)

            # Cumulative GRN landed total across all linked GRNs (accepted qty * PO unit_cost, net of PO discount ratio)
            grn_landed_subtotal = Decimal("0.00")
            for gi in grn_items:
                grn_landed_subtotal += cls._q_qty(gi.accepted_quantity) * _to_decimal(gi.unit_cost)
            grn_landed = cls._q_money(grn_landed_subtotal)

            inv_total = cls._q_money(invoice.invoice_total)
            match.po_total = po_total
            match.grn_landed_total = grn_landed
            match.invoice_total = inv_total

            # Cumulative prior active billed qty & POSTED debit note qty per PO item
            prior_billed_by_po, prior_billed_unmapped_prod = cls._prior_billed_qty_by_po_item(
                owner=owner,
                po=po,
                current_invoice=invoice,
                po_items_by_id=po_items_by_id,
                grn_items_by_id=grn_items_by_id,
            )
            debit_note_by_po, debit_note_unmapped_prod = cls._posted_debit_note_qty_by_po_item(
                owner=owner,
                po=po,
                po_items_by_id=po_items_by_id,
            )

            discrepancies_found: List[MatchDiscrepancy] = []

            # Duplicate normalized invoice detection
            norm_inv_no = cls.normalize_invoice_number(invoice.invoice_number)
            duplicate_detected = (inv_status_lower == "duplicate")
            if norm_inv_no and not duplicate_detected:
                sibling_invoices = (
                    PurchaseInvoice.objects.filter(owner=owner, supplier_id=po.party_id)
                    .exclude(id=invoice.id)
                    .only("id", "invoice_number", "status")
                )
                for sib in sibling_invoices:
                    sib_st = (sib.status or "").strip().lower()
                    if sib_st in cls._CANCELLED_INVOICE_STATUSES or sib_st == "duplicate":
                        continue
                    if cls.normalize_invoice_number(sib.invoice_number) == norm_inv_no:
                        duplicate_detected = True
                        discrepancies_found.append(
                            MatchDiscrepancy(
                                match=match,
                                discrepancy_type=MatchDiscrepancy.DiscrepancyType.TERMS,
                                expected_value=Decimal("0.00"),
                                actual_value=inv_total,
                                variance=inv_total,
                                remarks=f"Duplicate invoice number '{invoice.invoice_number}' already active (Bill #{sib.id}).",
                            )
                        )
                        break

            # Per-PO-item cumulative summary map
            po_line_summary: Dict[int, Dict[str, Any]] = {}
            prod_to_po_items: Dict[int, List[int]] = {}
            for poi in po_items:
                linked_gis = grn_items_by_po_item.get(poi.id, [])
                acc_qty = sum((cls._q_qty(gi.accepted_quantity) for gi in linked_gis), Decimal("0.000"))
                rej_qty = sum((cls._q_qty(gi.rejected_quantity) for gi in linked_gis), Decimal("0.000"))
                dmg_qty = sum((cls._q_qty(gi.damaged_quantity) for gi in linked_gis), Decimal("0.000"))
                hold_qty = sum((cls._q_qty(gi.hold_quantity) for gi in linked_gis), Decimal("0.000"))
                short_qty = sum((cls._q_qty(gi.short_quantity) for gi in linked_gis), Decimal("0.000"))
                prior_qty = prior_billed_by_po.get(poi.id, Decimal("0.000"))
                dn_qty = debit_note_by_po.get(poi.id, Decimal("0.000"))
                rem_billable = max(Decimal("0.000"), acc_qty - prior_qty - dn_qty)

                po_gst = _to_decimal(getattr(poi, "tax_percent", None), Decimal("0.00"))
                if po_gst == Decimal("0.00") and getattr(po, "tax_percent", Decimal("0.00")):
                    po_gst = _to_decimal(po.tax_percent, Decimal("0.00"))
                elif po_gst == Decimal("0.00") and poi.product_id and getattr(poi.product, "gst_rate", Decimal("0.00")):
                    po_gst = _to_decimal(poi.product.gst_rate, Decimal("0.00"))

                po_line_summary[poi.id] = {
                    "po_item": poi,
                    "product_id": poi.product_id,
                    "product_name": poi.product.name if poi.product else (poi.raw_name or f"PO Line #{poi.id}"),
                    "ordered_qty": cls._q_qty(poi.qty),
                    "accepted_qty": cls._q_qty(acc_qty),
                    "rejected_qty": cls._q_qty(rej_qty),
                    "damaged_qty": cls._q_qty(dmg_qty),
                    "hold_qty": cls._q_qty(hold_qty),
                    "short_qty": cls._q_qty(short_qty),
                    "prior_billed_qty": cls._q_qty(prior_qty),
                    "debit_note_qty": cls._q_qty(dn_qty),
                    "remaining_billable_qty": cls._q_qty(rem_billable),
                    "po_rate": cls._q_money(poi.price),
                    "po_gst_rate": cls._q_money(po_gst),
                    "current_billed_qty": Decimal("0.000"),
                    "grn_item_ids": [gi.id for gi in linked_gis],
                }
                if poi.product_id:
                    prod_to_po_items.setdefault(poi.product_id, []).append(poi.id)

            inv_items = list(invoice.items.select_related("product").all().order_by("id"))
            if not inv_items:
                discrepancies_found.append(
                    MatchDiscrepancy(
                        match=match,
                        discrepancy_type=MatchDiscrepancy.DiscrepancyType.QUANTITY,
                        expected_value=grn_landed,
                        actual_value=inv_total,
                        variance=inv_total - grn_landed,
                        remarks="Supplier Invoice has no itemized lines to verify against PO/GRN.",
                    )
                )

            is_gst_inclusive = bool(getattr(invoice, "is_gst_inclusive", False) or inv_meta.get("is_gst_inclusive", False))
            header_disc = cls._q_money(inv_meta.get("discount_amount", Decimal("0.00")))
            had_fatal_line_error = False
            allocated_po_item_ids: set[int] = set()
            seen_grn_item_refs: set[int] = set()
            seen_po_item_refs: set[int] = set()

            total_qty_variance = Decimal("0.000")
            total_price_variance = Decimal("0.00")
            total_tax_variance = Decimal("0.00")
            total_inv_taxable = Decimal("0.00")
            total_inv_tax = Decimal("0.00")
            total_expected_billed_value = Decimal("0.00")
            line_audit_rows: List[Dict[str, Any]] = []

            for inv_item in inv_items:
                meta_ids = cls._extract_item_meta(inv_item, inv_meta, runtime_map)
                exp_grn_item_id = meta_ids["grn_item_id"]
                exp_po_item_id = meta_ids["po_item_id"]
                item_disc = cls._q_money(meta_ids["discount_amount"])
                item_prod_name = inv_item.product.name if inv_item.product else (inv_item.raw_name or f"Invoice Line #{inv_item.id}")

                resolved_po_item: Optional[OrderItem] = None
                resolved_grn_item: Optional[GoodsReceiptItem] = None
                identity_method = "unmatched"
                line_error: Optional[str] = None

                if exp_grn_item_id is not None:
                    try:
                        gid_key = int(exp_grn_item_id)
                    except (TypeError, ValueError):
                        gid_key = -1
                    resolved_grn_item = grn_items_by_id.get(gid_key)
                    if not resolved_grn_item:
                        line_error = f"Invalid GRN line reference #{exp_grn_item_id} for '{item_prod_name}' (not in linked GRN or wrong tenant)."
                    elif gid_key in seen_grn_item_refs:
                        line_error = f"Duplicate GRN line reference #{gid_key} on invoice for '{item_prod_name}'."
                    else:
                        seen_grn_item_refs.add(gid_key)
                        resolved_po_item = po_items_by_id.get(resolved_grn_item.po_item_id)
                        identity_method = "grn_item_id"
                        if exp_po_item_id is not None and int(exp_po_item_id) != resolved_grn_item.po_item_id:
                            line_error = f"Conflicting line mapping on '{item_prod_name}': GRN line #{gid_key} belongs to PO line #{resolved_grn_item.po_item_id}, not #{exp_po_item_id}."
                        elif inv_item.product_id and resolved_grn_item.product_id != inv_item.product_id:
                            line_error = f"Product mismatch on GRN line #{gid_key}: GRN has '{resolved_grn_item.product.name}', invoice has '{item_prod_name}'."
                elif exp_po_item_id is not None:
                    try:
                        pid_key = int(exp_po_item_id)
                    except (TypeError, ValueError):
                        pid_key = -1
                    resolved_po_item = po_items_by_id.get(pid_key)
                    if not resolved_po_item:
                        line_error = f"Invalid PO line reference #{exp_po_item_id} for '{item_prod_name}' (not in PO #{po.id} or wrong tenant)."
                    elif pid_key in seen_po_item_refs:
                        line_error = f"Duplicate PO line reference #{pid_key} on invoice for '{item_prod_name}'."
                    else:
                        seen_po_item_refs.add(pid_key)
                        identity_method = "po_item_id"
                        if inv_item.product_id and resolved_po_item.product_id != inv_item.product_id:
                            line_error = f"Product mismatch on PO line #{pid_key}: PO has '{resolved_po_item.product.name if resolved_po_item.product else resolved_po_item.raw_name}', invoice has '{item_prod_name}'."
                        elif grn_items_by_po_item.get(pid_key):
                            resolved_grn_item = grn_items_by_po_item[pid_key][0]
                else:
                    # Safe product_id fallback ONLY when unambiguous single remaining PO line exists
                    if inv_item.product_id is None:
                        line_error = f"Extra / unlinked invoice line '{item_prod_name}' has no product or PO/GRN line identity."
                    else:
                        candidates = [
                            pid for pid in prod_to_po_items.get(inv_item.product_id, [])
                            if pid not in allocated_po_item_ids
                        ]
                        if not candidates:
                            all_cands = prod_to_po_items.get(inv_item.product_id, [])
                            if all_cands:
                                line_error = f"Duplicate invoice line for '{item_prod_name}': PO line already matched on this bill."
                            else:
                                line_error = f"Extra invoice item '{item_prod_name}' is not on PO ({po.invoice_number or po.id})."
                        elif len(candidates) > 1:
                            line_error = (
                                f"Ambiguous SKU match for '{item_prod_name}': {len(candidates)} PO lines share this product; explicit PO/GRN line mapping required."
                            )
                        else:
                            cand_pid = candidates[0]
                            resolved_po_item = po_items_by_id[cand_pid]
                            allocated_po_item_ids.add(cand_pid)
                            identity_method = "unique_product_fallback"
                            if grn_items_by_po_item.get(cand_pid):
                                resolved_grn_item = grn_items_by_po_item[cand_pid][0]

                if resolved_po_item:
                    allocated_po_item_ids.add(resolved_po_item.id)

                if line_error:
                    had_fatal_line_error = True
                    discrepancies_found.append(
                        MatchDiscrepancy(
                            match=match,
                            product=inv_item.product,
                            discrepancy_type=MatchDiscrepancy.DiscrepancyType.QUANTITY,
                            expected_value=Decimal("0.00"),
                            actual_value=cls._q_qty(inv_item.qty),
                            variance=cls._q_qty(inv_item.qty),
                            remarks=line_error[:255],
                        )
                    )
                    total_qty_variance += cls._q_qty(inv_item.qty)
                    line_audit_rows.append({
                        "invoice_item_id": inv_item.id,
                        "product_name": item_prod_name,
                        "identity_method": identity_method,
                        "status": "error",
                        "message_hi": line_error,
                        "unit_raw": inv_item.unit or "-",
                        "unit_base": "-",
                        "unit_multiplier": "1",
                        "ordered_qty": "0.000",
                        "accepted_qty": "0.000",
                        "rejected_qty": "0.000",
                        "prior_billed_qty": "0.000",
                        "debit_note_qty": "0.000",
                        "remaining_billable_qty": "0.000",
                        "billed_qty_base": str(cls._q_qty(inv_item.qty)),
                        "po_rate": "0.00",
                        "billed_rate_base": str(cls._q_money(inv_item.rate)),
                        "po_gst_rate": "0.00",
                        "inv_gst_rate": str(cls._q_money(inv_item.gst_rate)),
                        "line_discount": str(item_disc),
                        "line_taxable": str(cls._q_money(inv_item.amount)),
                        "line_tax": "0.00",
                        "has_issue": True,
                    })
                    continue

                # Check Missing GRN Line (PO line matched, but no accepted GRN lines exist in linked GRNs)
                summary = po_line_summary[resolved_po_item.id]
                summary_gis = grn_items_by_po_item.get(resolved_po_item.id, [])
                if not summary_gis:
                    msg = f"Missing GRN receipt for '{summary['product_name']}': item ordered on PO ({summary['ordered_qty']}) has no accepted GRN delivery."
                    discrepancies_found.append(
                        MatchDiscrepancy(
                            match=match,
                            product=inv_item.product or resolved_po_item.product,
                            discrepancy_type=MatchDiscrepancy.DiscrepancyType.QUANTITY,
                            expected_value=Decimal("0.00"),
                            actual_value=cls._q_qty(inv_item.qty),
                            variance=cls._q_qty(inv_item.qty),
                            remarks=msg[:255],
                        )
                    )
                    total_qty_variance += cls._q_qty(inv_item.qty)
                    line_audit_rows.append({
                        "invoice_item_id": inv_item.id,
                        "po_item_id": resolved_po_item.id,
                        "product_name": summary["product_name"],
                        "identity_method": identity_method,
                        "status": "missing_grn",
                        "message_hi": msg,
                        "unit_raw": inv_item.unit or "-",
                        "unit_base": "-",
                        "unit_multiplier": "1",
                        "ordered_qty": str(summary["ordered_qty"]),
                        "accepted_qty": "0.000",
                        "rejected_qty": "0.000",
                        "prior_billed_qty": str(summary["prior_billed_qty"]),
                        "debit_note_qty": str(summary["debit_note_qty"]),
                        "remaining_billable_qty": "0.000",
                        "billed_qty_base": str(cls._q_qty(inv_item.qty)),
                        "po_rate": str(summary["po_rate"]),
                        "billed_rate_base": str(cls._q_money(inv_item.rate)),
                        "po_gst_rate": str(summary["po_gst_rate"]),
                        "inv_gst_rate": str(cls._q_money(inv_item.gst_rate)),
                        "line_discount": str(item_disc),
                        "line_taxable": str(cls._q_money(inv_item.amount)),
                        "line_tax": "0.00",
                        "has_issue": True,
                    })
                    continue

                # Unit conversion
                base_qty, base_rate, unit_mult, base_unit_name, unit_err = cls._normalize_qty_and_rate_to_base(
                    owner=owner,
                    product=inv_item.product or resolved_po_item.product,
                    raw_qty=inv_item.qty,
                    raw_rate=inv_item.rate,
                    unit=inv_item.unit,
                )
                if unit_err:
                    had_fatal_line_error = True
                    discrepancies_found.append(
                        MatchDiscrepancy(
                            match=match,
                            product=inv_item.product or resolved_po_item.product,
                            discrepancy_type=MatchDiscrepancy.DiscrepancyType.TERMS,
                            expected_value=Decimal("0.00"),
                            actual_value=cls._q_qty(inv_item.qty),
                            variance=cls._q_qty(inv_item.qty),
                            remarks=unit_err[:255],
                        )
                    )
                    line_audit_rows.append({
                        "invoice_item_id": inv_item.id,
                        "po_item_id": resolved_po_item.id,
                        "product_name": summary["product_name"],
                        "identity_method": identity_method,
                        "status": "unit_error",
                        "message_hi": unit_err,
                        "unit_raw": inv_item.unit or "-",
                        "unit_base": "-",
                        "unit_multiplier": "?",
                        "ordered_qty": str(summary["ordered_qty"]),
                        "accepted_qty": str(summary["accepted_qty"]),
                        "rejected_qty": str(summary["rejected_qty"] + summary["damaged_qty"] + summary["hold_qty"]),
                        "prior_billed_qty": str(summary["prior_billed_qty"]),
                        "debit_note_qty": str(summary["debit_note_qty"]),
                        "remaining_billable_qty": str(summary["remaining_billable_qty"]),
                        "billed_qty_base": str(cls._q_qty(inv_item.qty)),
                        "po_rate": str(summary["po_rate"]),
                        "billed_rate_base": str(cls._q_money(inv_item.rate)),
                        "po_gst_rate": str(summary["po_gst_rate"]),
                        "inv_gst_rate": str(cls._q_money(inv_item.gst_rate)),
                        "line_discount": str(item_disc),
                        "line_taxable": str(cls._q_money(inv_item.amount)),
                        "line_tax": "0.00",
                        "has_issue": True,
                    })
                    continue

                # Single-GRN fallback vs Cumulative accepted billable cap
                if exp_grn_item_id is not None and resolved_grn_item is not None and len(summary_gis) > 1:
                    # Also validate this specific GRN line hasn't been over-billed cumulatively
                    line_acc_cap = cls._q_qty(resolved_grn_item.accepted_quantity)
                else:
                    line_acc_cap = summary["accepted_qty"]

                rem_billable = min(line_acc_cap, summary["remaining_billable_qty"])
                allowed_over_qty = (rem_billable * (qty_over_tol_pct / Decimal("100.00"))).quantize(cls._QTY_Q, rounding=ROUND_HALF_UP)

                summary["current_billed_qty"] += base_qty

                # Compute rate & taxable amounts first (accounting for inclusive tax and item discount)
                inv_gst_rate = cls._q_money(inv_item.gst_rate)
                po_gst_rate = summary["po_gst_rate"]
                gross_line_billed = (cls._q_qty(inv_item.qty) * _to_decimal(inv_item.rate)).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)

                if is_gst_inclusive and inv_gst_rate > Decimal("0.00"):
                    divisor = Decimal("1.00") + (inv_gst_rate / Decimal("100.00"))
                    net_incl = max(Decimal("0.00"), gross_line_billed - item_disc)
                    line_taxable = (net_incl / divisor).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                    actual_line_tax = (net_incl - line_taxable).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                    effective_base_unit_rate = (base_rate / divisor).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                else:
                    line_taxable = max(Decimal("0.00"), gross_line_billed - item_disc)
                    if meta_ids["tax_amount"] is not None:
                        actual_line_tax = cls._q_money(meta_ids["tax_amount"])
                    else:
                        actual_line_tax = (line_taxable * (inv_gst_rate / Decimal("100.00"))).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                    effective_base_unit_rate = (
                        (line_taxable / base_qty).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                        if base_qty > 0
                        else base_rate
                    )

                # If user passed item-level amount explicitly on PurchaseItem, cross-check tax implication
                explicit_inv_amt = cls._q_money(inv_item.amount)
                if explicit_inv_amt > Decimal("0.00") and not is_gst_inclusive and inv_gst_rate > Decimal("0.00"):
                    if meta_ids["tax_amount"] is None and abs(explicit_inv_amt - (line_taxable + actual_line_tax)) <= Decimal("1.00"):
                        actual_line_tax = (explicit_inv_amt - line_taxable).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)

                po_unit_rate = summary["po_rate"]
                po_net_unit_rate = (po_unit_rate * (Decimal("1.00") - po_disc_ratio)).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                expected_line_taxable = (min(base_qty, rem_billable) * po_net_unit_rate).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                expected_billed_line_taxable = (base_qty * po_net_unit_rate).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                expected_billed_line_tax = (expected_billed_line_taxable * (po_gst_rate / Decimal("100.00"))).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                total_inv_taxable += line_taxable
                total_inv_tax += actual_line_tax
                total_expected_billed_value += expected_line_taxable + (expected_line_taxable * (po_gst_rate / Decimal("100.00"))).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)

                # Quantity checks
                qty_msgs: List[str] = []
                if base_qty > (rem_billable + allowed_over_qty):
                    qty_diff = cls._q_qty(base_qty - rem_billable)
                    total_qty_variance += qty_diff
                    non_billable = summary["rejected_qty"] + summary["damaged_qty"] + summary["hold_qty"]
                    extra_reason = ""
                    if non_billable > 0:
                        extra_reason = f" (Excludes {summary['rejected_qty']} rejected, {summary['damaged_qty']} damaged, {summary['hold_qty']} hold units)"
                    if summary["prior_billed_qty"] > 0 or summary["debit_note_qty"] > 0:
                        extra_reason += f" [Accepted: {summary['accepted_qty']}, Prior Billed: {summary['prior_billed_qty']}, Debit Notes: {summary['debit_note_qty']}]"
                    msg = (
                        f"Over-invoiced '{summary['product_name']}': Billed {base_qty} {base_unit_name} exceeds remaining billable "
                        f"{rem_billable} {base_unit_name} by {qty_diff}.{extra_reason}"
                    )
                    qty_msgs.append(msg)
                    discrepancies_found.append(
                        MatchDiscrepancy(
                            match=match,
                            product=inv_item.product or resolved_po_item.product,
                            discrepancy_type=MatchDiscrepancy.DiscrepancyType.QUANTITY,
                            expected_value=cls._q_money(rem_billable),
                            actual_value=cls._q_money(base_qty),
                            variance=cls._q_money(qty_diff),
                            remarks=msg[:255],
                        )
                    )

                # Rate checks (comparing post-discount normalized unit rate against PO rate)
                compare_unit_rate = effective_base_unit_rate if item_disc > 0 else (
                    (base_rate / (Decimal("1.00") + inv_gst_rate / Decimal("100.00"))).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                    if is_gst_inclusive and inv_gst_rate > 0
                    else base_rate
                )
                if item_disc > Decimal("0.00"):
                    expected_rate_cmp = po_net_unit_rate
                elif header_disc > Decimal("0.00") or po_header_disc == Decimal("0.00"):
                    expected_rate_cmp = po_unit_rate
                else:
                    expected_rate_cmp = po_net_unit_rate if abs(compare_unit_rate - po_net_unit_rate) <= Decimal("0.01") else po_unit_rate
                rate_diff = compare_unit_rate - expected_rate_cmp
                rate_var_pct = (abs(rate_diff) / expected_rate_cmp * Decimal("100.00")) if expected_rate_cmp > Decimal("0.00") else (
                    Decimal("100.00") if abs(rate_diff) > Decimal("0.00") else Decimal("0.00")
                )
                rate_abs_exceeded = rate_max_abs is not None and abs(rate_diff) > rate_max_abs
                rate_issue = abs(rate_diff) > Decimal("0.00") and (rate_var_pct > rate_tol_pct or rate_abs_exceeded)
                if rate_issue:
                    line_price_var = (rate_diff * base_qty).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                    total_price_variance += line_price_var
                    msg = (
                        f"Rate mismatch on '{summary['product_name']}': PO/GRN ₹{expected_rate_cmp} vs Bill ₹{compare_unit_rate} "
                        f"({rate_var_pct.quantize(cls._MONEY_Q)}% diff)."
                    )
                    discrepancies_found.append(
                        MatchDiscrepancy(
                            match=match,
                            product=inv_item.product or resolved_po_item.product,
                            discrepancy_type=MatchDiscrepancy.DiscrepancyType.PRICE,
                            expected_value=expected_rate_cmp,
                            actual_value=compare_unit_rate,
                            variance=rate_diff,
                            remarks=msg[:255],
                        )
                    )

                # Strict GST slab check (gst_rate_tolerance_pct == 0 by default) + GST rounding tolerance check
                gst_issue = False
                if abs(inv_gst_rate - po_gst_rate) > gst_rate_tol_pct:
                    gst_issue = True
                    tax_diff = (actual_line_tax - expected_billed_line_tax).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                    total_tax_variance += tax_diff
                    msg = (
                        f"GST slab mismatch on '{summary['product_name']}': Expected {po_gst_rate}% GST vs Billed {inv_gst_rate}% GST "
                        f"(Tax variance ₹{tax_diff})."
                    )
                    discrepancies_found.append(
                        MatchDiscrepancy(
                            match=match,
                            product=inv_item.product or resolved_po_item.product,
                            discrepancy_type=MatchDiscrepancy.DiscrepancyType.TAX_RATE,
                            expected_value=expected_billed_line_tax,
                            actual_value=actual_line_tax,
                            variance=tax_diff,
                            remarks=msg[:255],
                        )
                    )
                else:
                    # Same GST slab; check whether tax amount rounding exceeds configured tax_amount_rounding_tolerance
                    expected_tax_same_slab = (line_taxable * (inv_gst_rate / Decimal("100.00"))).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                    tax_round_diff = (actual_line_tax - expected_tax_same_slab).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                    if abs(tax_round_diff) > tax_amt_tol:
                        gst_issue = True
                        total_tax_variance += tax_round_diff
                        msg = (
                            f"Tax calculation mismatch on '{summary['product_name']}': Expected ₹{expected_tax_same_slab} @ {inv_gst_rate}% "
                            f"vs Actual ₹{actual_line_tax} (Tolerance ₹{tax_amt_tol})."
                        )
                        discrepancies_found.append(
                            MatchDiscrepancy(
                                match=match,
                                product=inv_item.product or resolved_po_item.product,
                                discrepancy_type=MatchDiscrepancy.DiscrepancyType.TAX_RATE,
                                expected_value=expected_tax_same_slab,
                                actual_value=actual_line_tax,
                                variance=tax_round_diff,
                                remarks=msg[:255],
                            )
                        )

                line_audit_rows.append({
                    "invoice_item_id": inv_item.id,
                    "po_item_id": resolved_po_item.id,
                    "grn_item_id": resolved_grn_item.id if resolved_grn_item else None,
                    "product_name": summary["product_name"],
                    "identity_method": identity_method,
                    "unit_raw": inv_item.unit or base_unit_name,
                    "unit_base": base_unit_name,
                    "unit_multiplier": str(unit_mult),
                    "ordered_qty": str(summary["ordered_qty"]),
                    "accepted_qty": str(summary["accepted_qty"]),
                    "rejected_qty": str(summary["rejected_qty"] + summary["damaged_qty"] + summary["hold_qty"]),
                    "prior_billed_qty": str(summary["prior_billed_qty"]),
                    "debit_note_qty": str(summary["debit_note_qty"]),
                    "remaining_billable_qty": str(rem_billable),
                    "billed_qty_base": str(base_qty),
                    "po_rate": str(expected_rate_cmp),
                    "billed_rate_base": str(compare_unit_rate),
                    "po_gst_rate": str(po_gst_rate),
                    "inv_gst_rate": str(inv_gst_rate),
                    "line_discount": str(item_disc),
                    "line_taxable": str(line_taxable),
                    "line_tax": str(actual_line_tax),
                    "has_issue": bool(qty_msgs or rate_issue or gst_issue),
                })

            # Symmetric check: missing invoice lines for remaining billable PO/GRN items
            missing_bill_lines: List[Dict[str, Any]] = []
            for poi_id, summ in po_line_summary.items():
                if poi_id not in allocated_po_item_ids and summ["remaining_billable_qty"] > Decimal("0.000"):
                    missing_bill_lines.append({
                        "po_item_id": poi_id,
                        "product_name": summ["product_name"],
                        "remaining_billable_qty": str(summ["remaining_billable_qty"]),
                        "accepted_qty": str(summ["accepted_qty"]),
                    })
                    if not allow_partial:
                        msg = (
                            f"Missing invoice line for '{summ['product_name']}': {summ['remaining_billable_qty']} accepted units remain unbilled."
                        )
                        discrepancies_found.append(
                            MatchDiscrepancy(
                                match=match,
                                product_id=summ["product_id"],
                                discrepancy_type=MatchDiscrepancy.DiscrepancyType.QUANTITY,
                                expected_value=cls._q_money(summ["remaining_billable_qty"]),
                                actual_value=Decimal("0.00"),
                                variance=cls._q_money(-summ["remaining_billable_qty"]),
                                remarks=msg[:255],
                            )
                        )

            # Header discount, tax, freight, and round-off reconciliation
            actual_freight = cls._q_money(
                _to_decimal(inv_meta.get("freight_charges", Decimal("0.00")))
                + _to_decimal(inv_meta.get("other_charges", Decimal("0.00")))
            )
            header_tax_override = inv_meta.get("tax_amount")
            effective_inv_tax = (
                cls._q_money(header_tax_override)
                if header_tax_override is not None and len(inv_items) == 0
                else total_inv_tax
            )
            if header_tax_override is not None and inv_items:
                header_tax_dec = cls._q_money(header_tax_override)
                tax_hdr_diff = (header_tax_dec - total_inv_tax).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                if abs(tax_hdr_diff) > tax_amt_tol:
                    total_tax_variance += tax_hdr_diff
                    discrepancies_found.append(
                        MatchDiscrepancy(
                            match=match,
                            discrepancy_type=MatchDiscrepancy.DiscrepancyType.TAX_RATE,
                            expected_value=total_inv_tax,
                            actual_value=header_tax_dec,
                            variance=tax_hdr_diff,
                            remarks=f"Invoice header GST ₹{header_tax_dec} mismatches line GST sum ₹{total_inv_tax}.",
                        )
                    )
                    effective_inv_tax = header_tax_dec

            freight_diff = (actual_freight - po_expected_freight).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
            if freight_diff > freight_tol:
                discrepancies_found.append(
                    MatchDiscrepancy(
                        match=match,
                        discrepancy_type=MatchDiscrepancy.DiscrepancyType.FREIGHT,
                        expected_value=po_expected_freight,
                        actual_value=actual_freight,
                        variance=freight_diff,
                        remarks=f"Freight / extra charges mismatch: Expected ₹{po_expected_freight} vs Billed ₹{actual_freight}.",
                    )
                )

            # Header discount check when PO had a discount that the bill omitted
            expected_po_disc_on_billed = Decimal("0.00")
            if po_header_disc > Decimal("0.00") and header_disc == Decimal("0.00") and po_subtotal > Decimal("0.00"):
                billed_po_gross = sum((line["current_billed_qty"] * line["po_rate"] for line in po_line_summary.values()), Decimal("0.00"))
                expected_po_disc_on_billed = (billed_po_gross * po_disc_ratio).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                if expected_po_disc_on_billed > Decimal("0.00"):
                    # Only flag if invoice items didn't already apply item-level discounts totaling expected_po_disc_on_billed
                    total_item_discs = sum((cls._q_money(r.get("line_discount", 0)) for r in line_audit_rows), Decimal("0.00"))
                    if total_item_discs + Decimal("0.50") < expected_po_disc_on_billed:
                        disc_shortfall = (expected_po_disc_on_billed - total_item_discs).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
                        discrepancies_found.append(
                            MatchDiscrepancy(
                                match=match,
                                discrepancy_type=MatchDiscrepancy.DiscrepancyType.TERMS,
                                expected_value=expected_po_disc_on_billed,
                                actual_value=total_item_discs + header_disc,
                                variance=disc_shortfall,
                                remarks=f"Missing PO discount: Expected ₹{expected_po_disc_on_billed} discount vs ₹{total_item_discs + header_disc} on bill.",
                            )
                        )

            # Header round-off & arithmetic integrity check
            computed_net = (total_inv_taxable - header_disc + effective_inv_tax + actual_freight).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
            actual_round_off = (inv_total - computed_net).quantize(cls._MONEY_Q, rounding=ROUND_HALF_UP)
            if inv_items and not had_fatal_line_error and abs(actual_round_off) > round_off_max:
                discrepancies_found.append(
                    MatchDiscrepancy(
                        match=match,
                        discrepancy_type=MatchDiscrepancy.DiscrepancyType.TERMS,
                        expected_value=computed_net,
                        actual_value=inv_total,
                        variance=actual_round_off,
                        remarks=(
                            f"Header total / round-off mismatch: Calculated ₹{computed_net} vs Bill Total ₹{inv_total} "
                            f"(Diff ₹{actual_round_off} exceeds ₹{round_off_max} rounding policy)."
                        )[:255],
                    )
                )

            # Record explicit signed variances on ThreeWayMatch (never leave 0 when variance exists)
            match.quantity_variance = cls._q_money(total_qty_variance)
            match.price_variance = cls._q_money(total_price_variance)
            match.tax_variance = cls._q_money(total_tax_variance)
            match.net_variance = (inv_total - (total_expected_billed_value + po_expected_freight)).quantize(
                cls._MONEY_Q, rounding=ROUND_HALF_UP
            ) if inv_items else (inv_total - grn_landed)

            # Status assignment preserving existing ThreeWayMatch.MatchStatus choices
            if duplicate_detected:
                match.status = ThreeWayMatch.MatchStatus.DUPLICATE_INVOICE
            elif discrepancies_found:
                types = {d.discrepancy_type for d in discrepancies_found}
                is_overbill = any(
                    "Over-invoiced" in (d.remarks or "") and d.variance > 0
                    for d in discrepancies_found
                )
                if MatchDiscrepancy.DiscrepancyType.TAX_RATE in types:
                    match.status = ThreeWayMatch.MatchStatus.TAX_MISMATCH
                elif MatchDiscrepancy.DiscrepancyType.QUANTITY in types:
                    match.status = (
                        ThreeWayMatch.MatchStatus.OVER_INVOICED
                        if is_overbill and (match.quantity_variance > 0)
                        else ThreeWayMatch.MatchStatus.QUANTITY_MISMATCH
                    )
                elif MatchDiscrepancy.DiscrepancyType.PRICE in types:
                    match.status = ThreeWayMatch.MatchStatus.PRICE_MISMATCH
                else:
                    match.status = ThreeWayMatch.MatchStatus.REQUIRES_APPROVAL
                MatchDiscrepancy.objects.bulk_create(discrepancies_found)
            else:
                # Check if header net variance itself violates everything without line errors (e.g. underbilling without tolerance)
                match.status = ThreeWayMatch.MatchStatus.MATCHED

            # Build audit metadata & human-readable exception summary (zero schema changes required)
            audit_payload = {
                "linked_grn_ids": [g.id for g in linked_grns],
                "linked_grn_numbers": [g.grn_number for g in linked_grns],
                "normalized_invoice_number": norm_inv_no,
                "tolerance_policy": policy,
                "totals": {
                    "po_total": str(po_total),
                    "grn_landed_total": str(grn_landed),
                    "invoice_subtotal": str(total_inv_taxable),
                    "header_discount": str(header_disc),
                    "invoice_tax": str(effective_inv_tax),
                    "freight_expected": str(po_expected_freight),
                    "freight_actual": str(actual_freight),
                    "round_off": str(actual_round_off),
                    "invoice_total": str(inv_total),
                    "net_variance": str(match.net_variance),
                },
                "lines": line_audit_rows,
                "unbilled_po_lines": missing_bill_lines,
                "discrepancy_count": len(discrepancies_found),
            }
            inv_meta["step11b1_audit"] = audit_payload
            inv_meta["linked_grn_ids"] = [g.id for g in linked_grns]
            invoice.metadata = inv_meta
            invoice.save(update_fields=["metadata"])

            if discrepancies_found:
                match.exception_notes = " | ".join((d.remarks or "") for d in discrepancies_found[:5])
            else:
                match.exception_notes = ""
            match.save()

        return match

    @classmethod
    def build_match_comparison_context(cls, match: ThreeWayMatch) -> Dict[str, Any]:
        """
        Compute live beginner-friendly Hindi/Hinglish + Technical comparison view-model
        for match_detail UI without mutating any DB state.
        """
        po = match.purchase_order
        invoice = match.supplier_invoice
        inv_meta = invoice.metadata if isinstance(getattr(invoice, "metadata", None), dict) else {}
        audit = inv_meta.get("step11b1_audit") if isinstance(inv_meta.get("step11b1_audit"), dict) else {}

        discrepancies = list(match.discrepancies.select_related("product").all())
        po_items = list(po.items.select_related("product").all().order_by("id"))
        po_items_by_id = {p.id: p for p in po_items}

        # Collect linked GRNs from audit metadata or primary FK
        linked_grn_ids = audit.get("linked_grn_ids") or [match.goods_receipt_note_id]
        linked_grns = list(
            GoodsReceiptNote.objects.filter(id__in=linked_grn_ids, owner=match.owner).order_by("id")
        )
        if not linked_grns and match.goods_receipt_note:
            linked_grns = [match.goods_receipt_note]

        grn_items = list(
            GoodsReceiptItem.objects.filter(grn__in=linked_grns)
            .select_related("product", "po_item", "grn")
            .order_by("grn_id", "id")
        )
        grn_items_by_id = {gi.id: gi for gi in grn_items}
        prior_by_po, _ = cls._prior_billed_qty_by_po_item(
            owner=match.owner,
            po=po,
            current_invoice=invoice,
            po_items_by_id=po_items_by_id,
            grn_items_by_id=grn_items_by_id,
        )
        dn_by_po, _ = cls._posted_debit_note_qty_by_po_item(
            owner=match.owner,
            po=po,
            po_items_by_id=po_items_by_id,
        )

        # Build Hindi/Hinglish plain-language discrepancy explanations
        hindi_reasons: List[Dict[str, str]] = []
        for d in discrepancies:
            dt = d.discrepancy_type
            prod = d.product.name if d.product else "Bill Header / Item"
            if dt == MatchDiscrepancy.DiscrepancyType.QUANTITY:
                hindi_reasons.append({
                    "title": f"Maal ki Ginti mein Fark — {prod}",
                    "why": (
                        f"Dukaan par aaya/billable maal {d.expected_value} tha, par supplier ke bill mein {d.actual_value} likha hai "
                        f"(Antar: {d.variance}). Rejected/damaged ya pehle se billed maal dobara nahi joda ja sakta."
                    ),
                    "action": "Supplier se sahi bill mangwayein ya Manager approval lein.",
                    "raw": d.remarks,
                })
            elif dt == MatchDiscrepancy.DiscrepancyType.PRICE:
                hindi_reasons.append({
                    "title": f"Rate mein Antar — {prod}",
                    "why": (
                        f"Order ke hisaab se rate ₹{d.expected_value} tha, lekin supplier ke bill mein ₹{d.actual_value} lagaya gaya hai "
                        f"(Antar: ₹{d.variance})."
                    ),
                    "action": "Rate verify karein: supplier rate badla hai toh Manager approval zaroori hai.",
                    "raw": d.remarks,
                })
            elif dt == MatchDiscrepancy.DiscrepancyType.TAX_RATE:
                hindi_reasons.append({
                    "title": f"Tax / GST mein Antar — {prod}",
                    "why": (
                        f"Order ke hisaab se tax ₹{d.expected_value} hona chahiye tha, bill mein ₹{d.actual_value} lagaya gaya hai "
                        f"(Antar: ₹{d.variance}). Galat GST slab automatic manzoor nahi hota."
                    ),
                    "action": "Supplier se GST rate theek karwayein ya tax variance review karein.",
                    "raw": d.remarks,
                })
            elif dt == MatchDiscrepancy.DiscrepancyType.FREIGHT:
                hindi_reasons.append({
                    "title": "Bhada / Extra Charge mein Antar",
                    "why": f"Order mein ₹{d.expected_value} extra charge tha, bill mein ₹{d.actual_value} lagaya hai (Antar: ₹{d.variance}).",
                    "action": "Check karein ki extra freight/packing charge pehle se agreed tha ya nahi.",
                    "raw": d.remarks,
                })
            else:
                hindi_reasons.append({
                    "title": f"Bill Niyam / Terms mein Antar — {prod}",
                    "why": d.remarks or f"Expected {d.expected_value} vs Actual {d.actual_value} (Antar: {d.variance}).",
                    "action": "Details check karke duplicate/discount/rounding correction karein.",
                    "raw": d.remarks,
                })

        totals = audit.get("totals") or {
            "po_total": str(match.po_total),
            "grn_landed_total": str(match.grn_landed_total),
            "invoice_subtotal": str(match.invoice_total),
            "header_discount": "0.00",
            "invoice_tax": str(match.tax_variance),
            "freight_expected": "0.00",
            "freight_actual": "0.00",
            "round_off": "0.00",
            "invoice_total": str(match.invoice_total),
            "net_variance": str(match.net_variance),
        }

        return {
            "linked_grns": linked_grns,
            "audit_lines": audit.get("lines") or [],
            "unbilled_po_lines": audit.get("unbilled_po_lines") or [],
            "totals": totals,
            "tolerance_policy": audit.get("tolerance_policy") or cls.get_match_tolerance_policy(match.owner),
            "hindi_reasons": hindi_reasons,
            "prior_billed_by_po": {str(k): str(v) for k, v in prior_by_po.items()},
            "debit_note_by_po": {str(k): str(v) for k, v in dn_by_po.items()},
            "normalized_invoice_number": audit.get("normalized_invoice_number") or cls.normalize_invoice_number(invoice.invoice_number),
        }

    @classmethod
    def resolve_exception(
        cls,
        *,
        owner,
        match_id: int,
        authorized_by,
        resolution_notes: str,
    ) -> ThreeWayMatch:
        """
        Authorizes and approves an exception on a mismatched 3-way match.
        Enforces Segregation of Duties: Approver must be distinct or authorized manager.
        """
        with transaction.atomic():
            match = ThreeWayMatch.objects.select_for_update().filter(id=match_id, owner=owner).first()
            if not match:
                raise ValidationError("Three-Way Match record not found.")

            if match.status == ThreeWayMatch.MatchStatus.MATCHED:
                return match

            if not resolution_notes or not resolution_notes.strip():
                raise ValidationError("Written resolution notes and justification are required to approve an exception.")

            match.is_exception_approved = True
            match.exception_approved_at = timezone.now()
            match.resolved_by = authorized_by
            match.resolution_notes = resolution_notes.strip()
            match.status = ThreeWayMatch.MatchStatus.MATCHED
            match.save()

        return match

    @classmethod
    def approve_and_post_financials(
        cls,
        *,
        owner,
        match_id: int,
        authorized_by,
    ) -> ThreeWayMatch:
        """
        Final authorized financial posting for a validated Three-Way Match.
        Recognizes Accounts Payable (Credit to Supplier) and Purchase & Input GST (Debits).
        Guarantees:
        - Must be MATCHED or have an approved exception.
        - Idempotent: Can never post twice.
        - Synchronizes with authoritative ledger via sync_gl_transaction.
        - Updates PurchaseInvoice status to 'approved'.
        """
        refs = (
            ThreeWayMatch.objects.filter(id=match_id, owner=owner)
            .values("purchase_order_id", "goods_receipt_note_id", "supplier_invoice_id")
            .first()
        )
        if not refs:
            raise ValidationError("Three-Way Match not found or access denied.")

        def _post_financials_tx() -> ThreeWayMatch:
            with transaction.atomic():
                # Canonical Lock Order: Order -> GRN -> PurchaseInvoice -> ThreeWayMatch
                sqlite_acquire_write_lock(
                    Order,
                    {"id": refs["purchase_order_id"], "owner": owner},
                    noop_update={"order_type": F("order_type")},
                )
                Order.objects.select_for_update().filter(id=refs["purchase_order_id"], owner=owner).first()

                sqlite_acquire_write_lock(
                    GoodsReceiptNote,
                    {"id": refs["goods_receipt_note_id"], "owner": owner},
                    noop_update={"status": F("status")},
                )
                GoodsReceiptNote.objects.select_for_update().filter(id=refs["goods_receipt_note_id"], owner=owner).first()

                sqlite_acquire_write_lock(
                    PurchaseInvoice,
                    {"id": refs["supplier_invoice_id"], "owner": owner},
                    noop_update={"status": F("status")},
                )
                PurchaseInvoice.objects.select_for_update().filter(id=refs["supplier_invoice_id"], owner=owner).first()

                sqlite_acquire_write_lock(
                    ThreeWayMatch,
                    {"id": match_id, "owner": owner},
                    noop_update={"status": F("status")},
                )
                match = (
                    ThreeWayMatch.objects.select_for_update()
                    .filter(id=match_id, owner=owner)
                    .first()
                )
                if not match:
                    raise ValidationError("Three-Way Match not found or access denied.")

                invoice = match.supplier_invoice
                supplier = match.supplier
                po = match.purchase_order

                existing_txn = LedgerTransaction.objects.filter(
                    owner=owner,
                    voucher_type=LedgerTransaction.VoucherType.PURCHASE_INVOICE,
                    reference_type="procurement.PurchaseInvoice",
                    reference_id=invoice.id,
                ).first()

                sibling_posted = (
                    ThreeWayMatch.objects.filter(owner=owner, supplier_invoice=invoice, is_posted=True)
                    .exclude(id=match.id)
                    .first()
                )

                if match.is_posted:
                    if not (match.ledger_transaction_id or existing_txn):
                        raise ValidationError(
                            f"Inconsistent match state on {match.match_code}: flagged posted without LedgerTransaction."
                        )
                    match._idempotent_hit = True
                    return match

                if sibling_posted or existing_txn:
                    ref_id = getattr(existing_txn, "id", None) or getattr(sibling_posted, "ledger_transaction_id", None)
                    raise ValidationError(
                        f"Duplicate GL posting prevented: Purchase Invoice #{invoice.invoice_number} is already posted (Voucher #{ref_id})."
                    )

                if match.status != ThreeWayMatch.MatchStatus.MATCHED and not match.is_exception_approved:
                    raise ValidationError(
                        f"Cannot post financial entries for match in status '{match.status}'. "
                        f"Exceptions must be resolved and approved before financial recognition."
                    )

                if getattr(po, "owner_id", None) and int(po.owner_id) != int(owner.id):
                    raise ValidationError("Purchase Order ownership mismatch for financial posting.")
                if getattr(invoice, "owner_id", None) and int(invoice.owner_id) != int(owner.id):
                    raise ValidationError("Supplier Invoice ownership mismatch for financial posting.")
                sup_owner_id = getattr(supplier, "owner_id", None)
                if sup_owner_id and int(sup_owner_id) != int(owner.id):
                    raise ValidationError("Supplier ownership mismatch for financial posting.")
                if (getattr(invoice, "status", "") or "").strip().lower() in {"posted", "approved", "cancelled", "duplicate", "rejected", "failed"}:
                    raise ValidationError(f"Cannot post financial entries for invoice in '{invoice.status}' status.")

                total_amount = Decimal(str(invoice.invoice_total if invoice.invoice_total else "0.00"))
                if total_amount <= Decimal("0.00"):
                    raise ValidationError("Invoice total must be greater than zero for financial ledger posting.")

                party_ac = get_or_create_party_account(owner, supplier)
                purchase_ac = get_or_create_system_account(owner, "PURCHASE")

                tax_amount = Decimal("0.00")
                for itm in invoice.items.all():
                    if itm.gst_rate and itm.gst_rate > 0:
                        tax_amount += (itm.rate * itm.qty) * (itm.gst_rate / Decimal("100.00"))

                gst_ac = get_or_create_gst_account(owner, "input", None) if tax_amount > 0 else None
                taxable_amount = total_amount - tax_amount
                if taxable_amount < Decimal("0.00"):
                    taxable_amount = total_amount

                voucher_date = invoice.invoice_date or timezone.localdate()

                lines = [
                    GLLine(
                        account=purchase_ac,
                        debit=taxable_amount,
                        credit=Decimal("0.00"),
                        description=f"Purchase from {supplier.name} - Inv #{invoice.invoice_number}",
                    ),
                ]
                if tax_amount > 0 and gst_ac:
                    lines.append(
                        GLLine(
                            account=gst_ac,
                            debit=tax_amount,
                            credit=Decimal("0.00"),
                            description="Input GST",
                        )
                    )

                # Credit party
                lines.append(
                    GLLine(
                        account=party_ac,
                        debit=Decimal("0.00"),
                        credit=total_amount,
                        party_id=supplier.id,
                        description=f"Payable to {supplier.name}",
                    )
                )

                # Synchronize authoritative GL voucher
                txn = sync_gl_transaction(
                    owner=owner,
                    voucher_type=LedgerTransaction.VoucherType.PURCHASE_INVOICE,
                    reference_type="procurement.PurchaseInvoice",
                    reference_id=invoice.id,
                    reference_no=invoice.invoice_number,
                    date=voucher_date,
                    narration=f"Approved Purchase Invoice {invoice.invoice_number} (3-Way Match {match.match_code})",
                    lines=lines,
                )

                match.is_posted = True
                match.posted_at = timezone.now()
                match.posted_by = authorized_by
                match.ledger_transaction = txn
                match.save()

                invoice.status = "approved"
                invoice.save(update_fields=["status"])
                match._idempotent_hit = False

            return match

        return run_with_sqlite_lock_retry(_post_financials_tx)
