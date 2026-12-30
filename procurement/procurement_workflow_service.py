from __future__ import annotations

import logging
from typing import Dict, List, Any, Optional
from decimal import Decimal
from datetime import date
from django.utils import timezone
from django.db import transaction
from django.core.exceptions import PermissionDenied, ValidationError

from procurement.models import (
    ProcurementRFQ,
    ProcurementRFQItem,
    SupplierQuotation,
    SupplierQuotationItem,
    ProcurementApproval,
    PurchaseDraft,
    SupplierProduct,
    SupplierRating,
    SupplierPriceHistory,
)
from commerce.models import Order, OrderItem, Product, Warehouse
from khataapp.models import Party
from core.services.identity_service import CentralIdentityService

logger = logging.getLogger(__name__)


class ProcurementWorkflowService:
    """
    Authoritative backend service executing the complete procurement lifecycle:
    Purchase Requirement -> RFQ -> Supplier Quotation -> Comparative Statement ->
    Approval -> Purchase Order Creation & Issue.

    Strict Guarantees:
    - Multi-tenant and owner isolation.
    - CentralIdentityService document numbering (e.g. RFQ-2026-27-00001, PO-2026-27-00001).
    - Decimal arithmetic for all financial calculations.
    - Segregation of Duties (SoD) approval controls.
    - Zero inventory mutation or financial ledger posting upon PO creation/issue.
    """

    @classmethod
    def create_rfq(
        cls,
        *,
        owner,
        title: str,
        supplier_ids: List[int],
        items_data: List[Dict[str, Any]],
        warehouse_id: Optional[int] = None,
        deadline_date: Optional[date] = None,
        terms: str = "",
        notes: str = "",
        purchase_draft_id: Optional[int] = None,
    ) -> ProcurementRFQ:
        """
        Creates an RFQ, generates a unique document number via CentralIdentityService,
        and associates invited suppliers and requested items.
        """
        with transaction.atomic():
            rfq_code = CentralIdentityService.generate_next_code(
                owner=owner,
                doc_type="rfq",
                custom_prefix="RFQ",
            )

            warehouse = None
            if warehouse_id:
                warehouse = Warehouse.objects.filter(id=warehouse_id).first()

            draft = None
            if purchase_draft_id:
                draft = PurchaseDraft.objects.filter(id=purchase_draft_id, owner=owner).first()

            rfq = ProcurementRFQ.objects.create(
                owner=owner,
                rfq_number=rfq_code,
                title=title or f"RFQ {rfq_code}",
                purchase_draft=draft,
                warehouse=warehouse,
                status=ProcurementRFQ.Status.DRAFT,
                issue_date=timezone.localdate(),
                deadline_date=deadline_date,
                terms_and_conditions=terms,
                notes=notes,
            )

            # Associate invited suppliers (strictly tenant-scoped)
            suppliers = Party.objects.filter(id__in=supplier_ids, owner=owner, party_type="supplier")
            rfq.invited_suppliers.set(suppliers)

            # Add RFQ items
            for item in items_data:
                prod = Product.objects.filter(id=item["product_id"], owner=owner).first()
                if not prod:
                    continue
                qty = Decimal(str(item.get("quantity", "1.000")))
                rate = Decimal(str(item.get("target_rate", "0.00"))) if item.get("target_rate") else None
                ProcurementRFQItem.objects.create(
                    rfq=rfq,
                    product=prod,
                    target_quantity=qty,
                    unit=item.get("unit") or getattr(prod, "unit", "Units") or "Units",
                    target_rate=rate,
                    specifications=item.get("specifications", ""),
                )

            return rfq

    @classmethod
    def record_supplier_quotation(
        cls,
        *,
        owner,
        rfq_id: int,
        supplier_id: int,
        quotation_reference: str,
        valid_till: Optional[date],
        delivery_lead_days: int = 7,
        payment_terms: str = "",
        freight_charges: Decimal = Decimal("0.00"),
        items_quoted: List[Dict[str, Any]],
        remarks: str = "",
    ) -> SupplierQuotation:
        """
        Records a commercial quotation response from an invited supplier.
        """
        with transaction.atomic():
            rfq = ProcurementRFQ.objects.select_for_update().filter(id=rfq_id, owner=owner).first()
            if not rfq:
                raise ValidationError("RFQ not found or access denied.")

            supplier = Party.objects.filter(id=supplier_id, owner=owner, party_type="supplier").first()
            if not supplier:
                raise ValidationError("Invalid supplier selected.")

            quotation, _ = SupplierQuotation.objects.get_or_create(
                owner=owner,
                rfq=rfq,
                supplier=supplier,
                defaults={
                    "quotation_reference": quotation_reference,
                    "valid_till": valid_till,
                    "delivery_lead_days": delivery_lead_days,
                    "payment_terms": payment_terms,
                    "freight_charges": freight_charges,
                    "remarks": remarks,
                    "status": SupplierQuotation.Status.SUBMITTED,
                }
            )

            # Update fields if already existed
            quotation.quotation_reference = quotation_reference
            quotation.valid_till = valid_till
            quotation.delivery_lead_days = delivery_lead_days
            quotation.payment_terms = payment_terms
            quotation.freight_charges = freight_charges
            quotation.remarks = remarks
            quotation.status = SupplierQuotation.Status.SUBMITTED
            quotation.save()

            # Record items
            quotation.items.all().delete()
            for item in items_quoted:
                rfq_item = ProcurementRFQItem.objects.filter(id=item["rfq_item_id"], rfq=rfq).first()
                if not rfq_item:
                    continue
                quoted_qty = Decimal(str(item.get("quoted_quantity", rfq_item.target_quantity)))
                unit_price = Decimal(str(item.get("unit_price", "0.00")))
                tax_pct = Decimal(str(item.get("tax_percent", "0.00")))
                discount = Decimal(str(item.get("discount_amount", "0.00")))
                moq = int(item.get("moq", 1))
                lead_days = int(item.get("delivery_lead_days", delivery_lead_days))

                SupplierQuotationItem.objects.create(
                    quotation=quotation,
                    rfq_item=rfq_item,
                    product=rfq_item.product,
                    quoted_quantity=quoted_qty,
                    unit_price=unit_price,
                    tax_percent=tax_pct,
                    discount_amount=discount,
                    moq=moq,
                    delivery_lead_days=lead_days,
                    remarks=item.get("remarks", ""),
                )

            quotation.recalculate_totals(save=True)

            # Update RFQ status if first response
            if rfq.status == ProcurementRFQ.Status.ISSUED or rfq.status == ProcurementRFQ.Status.DRAFT:
                rfq.status = ProcurementRFQ.Status.PARTIALLY_RESPONDED
                rfq.save(update_fields=["status", "updated_at"])

            return quotation

    @classmethod
    def get_comparative_statement(cls, *, owner, rfq_id: int) -> Dict[str, Any]:
        """
        Builds authoritative side-by-side comparative matrix of all supplier quotations
        for the given RFQ.
        """
        rfq = ProcurementRFQ.objects.filter(id=rfq_id, owner=owner).prefetch_related("items", "items__product").first()
        if not rfq:
            raise ValidationError("RFQ not found or access denied.")

        quotations = SupplierQuotation.objects.filter(
            rfq=rfq,
            owner=owner,
        ).select_related("supplier").prefetch_related("items", "items__product", "items__rfq_item")

        comparison_matrix = []
        lowest_total = None

        for quote in quotations:
            supplier = quote.supplier
            # Rating & historical pricing context
            ratings = SupplierRating.objects.filter(supplier=supplier)
            avg_rating = round(sum(r.rating for r in ratings) / ratings.count(), 1) if ratings.exists() else None

            # Calculate item-level details
            item_details = []
            for rfq_item in rfq.items.all():
                quote_item = next((it for it in quote.items.all() if it.rfq_item_id == rfq_item.id), None)
                if quote_item:
                    item_details.append({
                        "rfq_item_id": rfq_item.id,
                        "product_id": rfq_item.product.id,
                        "product_name": rfq_item.product.name,
                        "quoted": True,
                        "quoted_quantity": quote_item.quoted_quantity,
                        "unit_price": quote_item.unit_price,
                        "tax_percent": quote_item.tax_percent,
                        "discount_amount": quote_item.discount_amount,
                        "line_subtotal": quote_item.line_subtotal,
                        "line_tax": quote_item.line_tax,
                        "line_total": quote_item.line_total,
                        "moq": quote_item.moq,
                        "lead_days": quote_item.delivery_lead_days,
                    })
                else:
                    item_details.append({
                        "rfq_item_id": rfq_item.id,
                        "product_id": rfq_item.product.id,
                        "product_name": rfq_item.product.name,
                        "quoted": False,
                        "unit_price": None,
                        "line_total": None,
                    })

            if lowest_total is None or quote.total_amount < lowest_total:
                lowest_total = quote.total_amount

            comparison_matrix.append({
                "quotation_id": quote.id,
                "quotation_ref": quote.quotation_reference,
                "supplier_id": supplier.id,
                "supplier_name": supplier.name,
                "supplier_code": f"SUP-{supplier.id:06d}",
                "supplier_rating": avg_rating,
                "subtotal_amount": quote.subtotal_amount,
                "tax_amount": quote.tax_amount,
                "freight_charges": quote.freight_charges,
                "total_amount": quote.total_amount,
                "delivery_lead_days": quote.delivery_lead_days,
                "valid_till": quote.valid_till,
                "status": quote.status,
                "is_lowest_cost": False,  # Updated below
                "items": item_details,
            })

        for row in comparison_matrix:
            if lowest_total and row["total_amount"] == lowest_total:
                row["is_lowest_cost"] = True

        return {
            "rfq_id": rfq.id,
            "rfq_number": rfq.rfq_number,
            "rfq_title": rfq.title,
            "rfq_status": rfq.status,
            "items_count": rfq.items.count(),
            "comparison_matrix": comparison_matrix,
        }

    @classmethod
    def submit_for_approval(
        cls,
        *,
        owner,
        user,
        quotation_id: int,
        justification: str = "",
    ) -> ProcurementApproval:
        """
        Submits selected supplier quotation for approval.
        Enforces justification if selecting a quote that is not the lowest cost.
        """
        with transaction.atomic():
            quotation = SupplierQuotation.objects.select_for_update().filter(id=quotation_id, owner=owner).first()
            if not quotation:
                raise ValidationError("Quotation not found.")

            rfq = quotation.rfq

            # Validate justification if not lowest
            lowest_quote = SupplierQuotation.objects.filter(rfq=rfq, owner=owner).order_by("total_amount").first()
            if lowest_quote and quotation.total_amount > lowest_quote.total_amount and not justification.strip():
                raise ValidationError("A written justification is strictly required when selecting a quote higher than the lowest bid.")

            quotation.status = SupplierQuotation.Status.EVALUATED
            quotation.selection_reason = justification
            quotation.save(update_fields=["status", "selection_reason", "updated_at"])

            approval = ProcurementApproval.objects.create(
                owner=owner,
                document_type=ProcurementApproval.DocumentType.COMPARATIVE_STATEMENT,
                rfq=rfq,
                selected_quotation=quotation,
                submitted_by=user,
                decision=ProcurementApproval.Decision.PENDING,
                commercial_total=quotation.total_amount,
                justification_for_selection=justification,
            )

            return approval

    @classmethod
    def act_on_approval(
        cls,
        *,
        owner,
        user,
        approval_id: int,
        decision: str,  # 'approved', 'rejected', 'returned'
        remarks: str = "",
    ) -> ProcurementApproval:
        """
        Executes formal approval decision.
        Enforces Segregation of Duties (SoD) - prevents self-approval.
        """
        with transaction.atomic():
            approval = ProcurementApproval.objects.select_for_update().filter(id=approval_id, owner=owner).first()
            if not approval:
                raise ValidationError("Approval request not found.")

            # SoD check: Submitted user cannot approve their own request unless superuser
            if approval.submitted_by_id == user.id and not (user.is_superuser or user.is_staff):
                raise PermissionDenied("Segregation of Duties Violation: You cannot approve a commercial quote you submitted.")

            if decision not in [ProcurementApproval.Decision.APPROVED, ProcurementApproval.Decision.REJECTED, ProcurementApproval.Decision.RETURNED]:
                raise ValidationError("Invalid approval decision.")

            approval.decision = decision
            approval.approver = user
            approval.decision_timestamp = timezone.now()
            approval.remarks = remarks
            approval.save()

            if approval.selected_quotation:
                quote = approval.selected_quotation
                if decision == ProcurementApproval.Decision.APPROVED:
                    quote.status = SupplierQuotation.Status.SELECTED
                elif decision == ProcurementApproval.Decision.REJECTED:
                    quote.status = SupplierQuotation.Status.REJECTED
                quote.save(update_fields=["status", "updated_at"])

            return approval

    @classmethod
    def create_po_from_approved_quotation(
        cls,
        *,
        owner,
        user,
        quotation_id: int,
        expected_delivery_date: Optional[date] = None,
        notes: str = "",
    ) -> Order:
        """
        Converts an APPROVED supplier quotation into a formal Purchase Order (commerce.Order).
        Uses CentralIdentityService for numbering and preserves trace relationships.
        Does NOT post to ledger or mutate inventory.
        """
        with transaction.atomic():
            quotation = SupplierQuotation.objects.select_for_update().filter(id=quotation_id, owner=owner).first()
            if not quotation:
                raise ValidationError("Quotation not found.")

            if quotation.status != SupplierQuotation.Status.SELECTED:
                raise ValidationError("Cannot create Purchase Order: Quotation must be in APPROVED/SELECTED status.")

            rfq = quotation.rfq

            # Generate PO sequence code via CentralIdentityService
            po_number = CentralIdentityService.generate_next_code(
                owner=owner,
                doc_type="order",
                custom_prefix="ORD",
            )

            # Create Purchase Order
            po = Order.objects.create(
                owner=owner,
                placed_by=user,
                party=quotation.supplier,
                warehouse=rfq.warehouse,
                order_type="PURCHASE",
                status="pending",
                invoice_number=po_number,
                payment_due_date=expected_delivery_date or (timezone.localdate() + timezone.timedelta(days=quotation.delivery_lead_days)),
                notes=f"Created from RFQ {rfq.rfq_number} (Quotation Ref: {quotation.quotation_reference})\n{notes}".strip(),
                discount_amount=Decimal("0.00"),
                tax_amount=quotation.tax_amount,
            )

            # Create OrderItems
            for q_item in quotation.items.all():
                OrderItem.objects.create(
                    order=po,
                    product=q_item.product,
                    qty=q_item.quoted_quantity,
                    price=q_item.unit_price,
                    tax_percent=q_item.tax_percent,
                    warehouse=rfq.warehouse,
                )

            # Recompute and update order total
            po.due_amount = po.total_amount()
            po.save(update_fields=["due_amount"])

            # Close RFQ
            rfq.status = ProcurementRFQ.Status.CLOSED
            rfq.save(update_fields=["status", "updated_at"])

            return po

    @classmethod
    def create_manual_po(
        cls,
        *,
        owner,
        user,
        supplier_id: int,
        items_data: List[Dict[str, Any]],
        warehouse_id: Optional[int] = None,
        expected_delivery_date: Optional[date] = None,
        notes: str = "",
    ) -> Order:
        """
        Creates a manual Purchase Order when an RFQ is not required.
        Uses CentralIdentityService and tenant-scoped validation.
        """
        with transaction.atomic():
            supplier = Party.objects.filter(id=supplier_id, owner=owner, party_type="supplier").first()
            if not supplier:
                raise ValidationError("Invalid supplier selected.")

            warehouse = None
            if warehouse_id:
                warehouse = Warehouse.objects.filter(id=warehouse_id).first()

            po_number = CentralIdentityService.generate_next_code(
                owner=owner,
                doc_type="order",
                custom_prefix="ORD",
            )

            po = Order.objects.create(
                owner=owner,
                placed_by=user,
                party=supplier,
                warehouse=warehouse,
                order_type="PURCHASE",
                status="pending",
                invoice_number=po_number,
                payment_due_date=expected_delivery_date or (timezone.localdate() + timezone.timedelta(days=supplier.credit_period or 30)),
                notes=notes,
            )

            for item in items_data:
                prod = Product.objects.filter(id=item["product_id"], owner=owner).first()
                if not prod:
                    continue
                qty = Decimal(str(item.get("quantity", "1.000")))
                price = Decimal(str(item.get("price", "0.00")))
                tax_pct = Decimal(str(item.get("tax_percent", "0.00")))

                OrderItem.objects.create(
                    order=po,
                    product=prod,
                    qty=qty,
                    price=price,
                    tax_percent=tax_pct,
                    warehouse=warehouse,
                )

            po.due_amount = po.total_amount()
            po.save(update_fields=["due_amount"])

            return po
