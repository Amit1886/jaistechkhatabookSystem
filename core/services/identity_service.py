from __future__ import annotations

import logging
from datetime import datetime, date
from typing import Optional, Tuple, Any

from django.db import transaction, models
from django.utils import timezone
from django.core.exceptions import ValidationError

from core.models import DocumentSequenceDefinition, DocumentSequenceAllocation

logger = logging.getLogger(__name__)


def get_current_financial_year(target_date: Optional[date] = None) -> str:
    """
    Computes Indian Financial Year format 'YYYY-YY', e.g., '2026-27'.
    Indian FY starts on April 1 and ends on March 31.
    """
    d = target_date or timezone.now().date()
    year = d.year
    if d.month >= 4:
        next_yy = str(year + 1)[-2:]
        return f"{year}-{next_yy}"
    else:
        prev_year = year - 1
        curr_yy = str(year)[-2:]
        return f"{prev_year}-{curr_yy}"


class CentralIdentityService:
    """
    Centralized, concurrency-safe unique identity and document numbering service.
    
    Guarantees:
    1. Thread-safe & multi-process safe atomic allocation using `select_for_update()`.
    2. Tenant/Owner isolation.
    3. Custom document formats: [COMPANY]-[BRANCH]-[DOCTYPE]-[FY]-[SEQ].
    4. Series resetting policies (financial_year, calendar_year, monthly, continuous).
    5. No-reuse of cancelled or voided document sequences.
    6. Full backward compatibility with existing legacy identifiers (UUID-based or legacy seq).
    """

    DEFAULT_PREFIXES = {
        "invoice": "INV",
        "order": "ORD",
        "purchase_order": "PO",
        "purchase_invoice": "PI",
        "goods_receipt": "GRN",
        "sales_voucher": "SV",
        "journal_voucher": "JV",
        "payment": "PAY",
        "receipt": "REC",
        "stock_transfer": "ST",
        "supplier": "SUP",
        "customer": "CUS",
        "product": "PRD",
        "warehouse": "WH",
        "partner": "PAR",
    }

    @classmethod
    def get_or_create_sequence_def(
        cls,
        *,
        owner,
        doc_type: str,
        company_code: str = "",
        branch_code: str = "",
        target_date: Optional[date] = None,
        custom_prefix: Optional[str] = None,
        padding: int = 5,
        separator: str = "-",
        reset_policy: str = "financial_year",
    ) -> DocumentSequenceDefinition:
        """
        Retrieves or creates the appropriate DocumentSequenceDefinition scope.
        """
        doc_type = doc_type.strip().lower()
        fy = ""
        if reset_policy == "financial_year":
            fy = get_current_financial_year(target_date)
        elif reset_policy == "calendar_year":
            d = target_date or timezone.now().date()
            fy = str(d.year)
        elif reset_policy == "monthly":
            d = target_date or timezone.now().date()
            fy = f"{d.year}{d.month:02d}"

        prefix = custom_prefix if custom_prefix is not None else cls.DEFAULT_PREFIXES.get(doc_type, doc_type.upper()[:4])

        seq_def, created = DocumentSequenceDefinition.objects.get_or_create(
            owner=owner,
            doc_type=doc_type,
            company_code=company_code or "",
            branch_code=branch_code or "",
            financial_year=fy,
            defaults={
                "prefix": prefix,
                "separator": separator,
                "padding": padding,
                "current_number": 0,
                "reset_policy": reset_policy,
                "is_active": True,
            },
        )
        return seq_def

    @classmethod
    def generate_next_code(
        cls,
        *,
        owner,
        doc_type: str,
        company_code: str = "",
        branch_code: str = "",
        target_date: Optional[date] = None,
        custom_prefix: Optional[str] = None,
        target_content_type: str = "",
        target_object_id: str = "",
        allocated_by=None,
        max_retries: int = 5,
    ) -> str:
        """
        Atomically generates and records the next sequential human-readable code.
        Implements concurrency retry loop for SQLite / database busy locks.
        """
        import time
        from django.db.utils import OperationalError

        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    seq_def = cls.get_or_create_sequence_def(
                        owner=owner,
                        doc_type=doc_type,
                        company_code=company_code,
                        branch_code=branch_code,
                        target_date=target_date,
                        custom_prefix=custom_prefix,
                    )

                    # Atomic row lock on sequence definition
                    locked_seq = DocumentSequenceDefinition.objects.select_for_update().get(id=seq_def.id)
                    next_num = locked_seq.current_number + 1

                    # Format components: [COMP]-[BRANCH]-[PREFIX]-[FY]-[PADDED_NUM]
                    parts = []
                    if locked_seq.company_code:
                        parts.append(locked_seq.company_code)
                    if locked_seq.branch_code:
                        parts.append(locked_seq.branch_code)
                    if locked_seq.prefix:
                        parts.append(locked_seq.prefix)
                    if locked_seq.financial_year:
                        parts.append(locked_seq.financial_year)

                    num_str = str(next_num).zfill(locked_seq.padding)
                    parts.append(num_str)

                    formatted_code = locked_seq.separator.join(parts)

                    # Update sequence count
                    locked_seq.current_number = next_num
                    locked_seq.save(update_fields=["current_number", "updated_at"])

                    # Record allocation audit entry
                    DocumentSequenceAllocation.objects.create(
                        sequence_def=locked_seq,
                        allocated_number=next_num,
                        formatted_code=formatted_code,
                        target_content_type=target_content_type,
                        target_object_id=str(target_object_id) if target_object_id else "",
                        status="allocated",
                        allocated_by=allocated_by or owner,
                    )

                    logger.info("Allocated new document code %s for owner %s (%s)", formatted_code, owner.id, doc_type)
                    return formatted_code
            except OperationalError as oe:
                if "locked" in str(oe).lower() and attempt < max_retries - 1:
                    time.sleep(0.05 * (2 ** attempt))
                    continue
                raise

    @classmethod
    @transaction.atomic
    def void_code(
        cls,
        *,
        owner,
        formatted_code: str,
        reason: str,
    ) -> bool:
        """
        Marks an allocated code as voided/cancelled.
        Guarantees that the number cannot be reused or re-allocated to a different document.
        """
        try:
            alloc = DocumentSequenceAllocation.objects.select_for_update().get(
                sequence_def__owner=owner,
                formatted_code=formatted_code,
            )
            alloc.status = "voided"
            alloc.cancellation_reason = reason
            alloc.save(update_fields=["status", "cancellation_reason"])
            logger.warning("Document code %s marked as VOIDED: %s", formatted_code, reason)
            return True
        except DocumentSequenceAllocation.DoesNotExist:
            logger.error("Attempted to void non-existent code %s for owner %s", formatted_code, owner.id)
            return False

    @classmethod
    def get_document_source_relationships(
        cls,
        doc_type: str,
        doc_id: Any,
        owner=None,
        *,
        allow_superuser: bool = False,
    ) -> dict:
        """
        Universal transaction relationship resolver.
        Retrieves real predecessor, current, successor, payment, and party links for any ERP object,
        strictly scoped to the resolved business owner unless allow_superuser=True.
        """
        rel = {
            "source": None,
            "current": None,
            "successors": [],
            "party": None,
            "payments": [],
            "ledger_entries": [],
        }

        from core.services.business_context import resolve_business_owner

        scoped_owner = None if allow_superuser else resolve_business_owner(owner)
        if scoped_owner is None and not allow_superuser:
            return rel

        doc_type = (doc_type or "").lower().strip()
        from commerce.models import Invoice, Order
        from khataapp.models import Party

        if doc_type in ("invoice", "sales_invoice"):
            inv_qs = Invoice.objects.filter(id=doc_id).select_related("order", "order__party")
            if scoped_owner is not None:
                inv_qs = inv_qs.filter(order__owner=scoped_owner)
            inv = inv_qs.first()
            if inv:
                rel["current"] = {
                    "type": "invoice",
                    "id": inv.id,
                    "code": inv.number,
                    "status": inv.status,
                    "amount": float(inv.amount or 0),
                    "url": f"/commerce/invoices/{inv.id}/",
                }
                if inv.order:
                    rel["source"] = {
                        "type": "order",
                        "id": inv.order.id,
                        "code": inv.order.invoice_number or f"ORD-#{inv.order.id}",
                        "status": inv.order.status,
                        "url": f"/commerce/orders/{inv.order.id}/",
                    }
                    if hasattr(inv.order, "party") and inv.order.party:
                        if scoped_owner is None or inv.order.party.owner_id == scoped_owner.id:
                            rel["party"] = {
                                "type": "party",
                                "id": inv.order.party.id,
                                "code": f"PARTY-#{inv.order.party.id}",
                                "name": inv.order.party.name,
                                "party_type": inv.order.party.party_type,
                                "url": f"/parties/{inv.order.party.id}/",
                            }
                # Successor payments (exclude soft-deleted & cross-tenant)
                pay_qs = inv.payments.filter(is_deleted=False)
                if scoped_owner is not None:
                    pay_qs = pay_qs.filter(invoice__order__owner=scoped_owner)
                for p in pay_qs:
                    rel["payments"].append({
                        "type": "payment",
                        "id": p.id,
                        "code": p.reference or f"PAY-#{p.id}",
                        "amount": float(p.amount or 0),
                        "status": "settled",
                        "url": f"/commerce/payments/{p.id}/",
                    })

        elif doc_type in ("order", "purchase_order", "sales_order"):
            ord_qs = Order.objects.filter(id=doc_id).select_related("party")
            if scoped_owner is not None:
                ord_qs = ord_qs.filter(owner=scoped_owner)
            ord_obj = ord_qs.first()
            if ord_obj:
                rel["current"] = {
                    "type": "order",
                    "id": ord_obj.id,
                    "code": ord_obj.invoice_number or f"ORD-#{ord_obj.id}",
                    "status": ord_obj.status,
                    "amount": float(ord_obj.total_amount()),
                    "url": f"/commerce/orders/{ord_obj.id}/",
                }
                if hasattr(ord_obj, "party") and ord_obj.party:
                    if scoped_owner is None or ord_obj.party.owner_id == scoped_owner.id:
                        rel["party"] = {
                            "type": "party",
                            "id": ord_obj.party.id,
                            "code": f"PARTY-#{ord_obj.party.id}",
                            "name": ord_obj.party.name,
                            "party_type": ord_obj.party.party_type,
                            "url": f"/parties/{ord_obj.party.id}/",
                        }
                # Successor invoice (OneToOne `invoice` or related invoices if present)
                inv = getattr(ord_obj, "invoice", None)
                if inv and (scoped_owner is None or getattr(ord_obj, "owner_id", None) == scoped_owner.id):
                    rel["successors"].append({
                        "type": "invoice",
                        "id": inv.id,
                        "code": inv.number,
                        "status": inv.status,
                        "amount": float(inv.amount or 0),
                        "url": f"/commerce/invoices/{inv.id}/",
                    })

        elif doc_type in ("party", "supplier", "customer"):
            party_qs = Party.objects.filter(id=doc_id)
            if scoped_owner is not None:
                party_qs = party_qs.filter(owner=scoped_owner)
            party = party_qs.first()
            if party:
                rel["current"] = {
                    "type": "party",
                    "id": party.id,
                    "code": f"PARTY-#{party.id}",
                    "name": party.name,
                    "party_type": party.party_type,
                    "url": f"/parties/{party.id}/",
                }

        return rel
