from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Iterable, Optional

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from ledger.models import (
    FinancialPeriod,
    ImmutableJournalPosting,
    JournalReversal,
    JournalVoucher,
    LedgerAccount,
    LedgerEntry,
    LedgerTransaction,
    StockLedger,
    StockTransfer,
)
from ledger.services.concurrency import (
    record_posting_failure,
    run_with_sqlite_lock_retry,
    sqlite_acquire_write_lock,
)

logger = logging.getLogger(__name__)


class ImmutablePostingError(ValueError):
    """Raised when an immutable journal operation would mutate history."""


# -----------------------------
# Ledger Account Helpers
# -----------------------------

SYSTEM_ACCOUNTS = {
    "CASH": ("Cash", LedgerAccount.AccountType.ASSET),
    "BANK": ("Bank", LedgerAccount.AccountType.ASSET),
    "SALES": ("Sales", LedgerAccount.AccountType.INCOME),
    "PURCHASE": ("Purchase", LedgerAccount.AccountType.EXPENSE),
    "OUTPUT_GST": ("Output GST", LedgerAccount.AccountType.LIABILITY),
    "INPUT_GST": ("Input GST", LedgerAccount.AccountType.ASSET),
}


def _to_decimal(value, default=Decimal("0.00")) -> Decimal:
    if value is None:
        return default
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except Exception:
        return default


def get_or_create_system_account(owner, code: str) -> LedgerAccount:
    code = (code or "").strip().upper()
    if code not in SYSTEM_ACCOUNTS:
        raise ValueError(f"Unknown system account code: {code}")

    name, account_type = SYSTEM_ACCOUNTS[code]
    account, created = LedgerAccount.objects.get_or_create(
        owner=owner,
        code=code,
        defaults={
            "name": name,
            "account_type": account_type,
            "is_system": True,
        },
    )
    updates = {}
    if account.name != name:
        updates["name"] = name
    if account.account_type != account_type:
        updates["account_type"] = account_type
    if not account.is_system:
        updates["is_system"] = True
    if updates:
        LedgerAccount.objects.filter(id=account.id).update(**updates)
        for k, v in updates.items():
            setattr(account, k, v)
    return account


def get_or_create_gst_account(owner, direction: str, rate: Decimal | None = None) -> LedgerAccount:
    """
    Create GST ledgers in a ledger-wise manner (foundation-ready).

    Examples:
    - OUTPUT_GST_18
    - INPUT_GST_12
    """
    direction = (direction or "").strip().lower()
    if direction not in {"output", "input"}:
        raise ValueError("direction must be 'output' or 'input'")

    base_code = "OUTPUT_GST" if direction == "output" else "INPUT_GST"
    base = get_or_create_system_account(owner, base_code)

    if rate is None:
        return base

    try:
        rate_str = str(_to_decimal(rate).quantize(Decimal("0.01"))).rstrip("0").rstrip(".")
    except Exception:
        return base

    code = f"{base_code}_{rate_str}"
    name = f"{base.name} @ {rate_str}%"

    account, created = LedgerAccount.objects.get_or_create(
        owner=owner,
        code=code,
        defaults={
            "name": name,
            "account_type": base.account_type,
            "is_system": True,
        },
    )
    if not created and (account.name != name or account.account_type != base.account_type or not account.is_system):
        LedgerAccount.objects.filter(id=account.id).update(
            name=name,
            account_type=base.account_type,
            is_system=True,
        )
        account.name = name
        account.account_type = base.account_type
        account.is_system = True
    return account


def get_or_create_party_account(owner, party) -> Optional[LedgerAccount]:
    if not party:
        return None

    party_type = getattr(party, "party_type", None) or ""
    if party_type == "customer":
        acc_type = LedgerAccount.AccountType.ASSET
    elif party_type == "supplier":
        acc_type = LedgerAccount.AccountType.LIABILITY
    else:
        acc_type = LedgerAccount.AccountType.OTHER

    code = f"PARTY_{party.id}"
    name = getattr(party, "name", "") or code

    account, created = LedgerAccount.objects.get_or_create(
        owner=owner,
        code=code,
        defaults={
            "name": name,
            "account_type": acc_type,
            "is_system": False,
            "party": party,
        },
    )

    updates = {}
    if account.party_id != getattr(party, "id", None):
        updates["party"] = party
    if account.name != name:
        updates["name"] = name
    if account.account_type != acc_type:
        updates["account_type"] = acc_type
    if updates:
        LedgerAccount.objects.filter(id=account.id).update(**updates)
        for k, v in updates.items():
            setattr(account, k, v)

    return account


def get_or_create_expense_account(owner, category) -> LedgerAccount:
    if category:
        code = f"EXP_CAT_{category.id}"
        name = getattr(category, "name", "") or code
    else:
        code = "EXP_MISC"
        name = "Misc Expense"

    account, created = LedgerAccount.objects.get_or_create(
        owner=owner,
        code=code,
        defaults={
            "name": name,
            "account_type": LedgerAccount.AccountType.EXPENSE,
            "is_system": True,
        },
    )
    if not created and (account.name != name or account.account_type != LedgerAccount.AccountType.EXPENSE):
        LedgerAccount.objects.filter(id=account.id).update(
            name=name,
            account_type=LedgerAccount.AccountType.EXPENSE,
        )
        account.name = name
        account.account_type = LedgerAccount.AccountType.EXPENSE
    return account


# -----------------------------
# Posting Primitives (GL)
# -----------------------------

@dataclass(frozen=True)
class GLLine:
    account: LedgerAccount
    debit: Decimal = Decimal("0.00")
    credit: Decimal = Decimal("0.00")
    description: str = ""
    party_id: int | None = None


def _validate_gl_lines(lines: Iterable[GLLine]) -> tuple[Decimal, Decimal]:
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")

    for line in lines:
        debit = _to_decimal(line.debit)
        credit = _to_decimal(line.credit)
        if debit < 0 or credit < 0:
            raise ValueError("Debit/Credit must be non-negative")
        if (debit > 0 and credit > 0) or (debit == 0 and credit == 0):
            raise ValueError("Each GL line must be either debit or credit (non-zero).")
        total_debit += debit
        total_credit += credit

    if total_debit != total_credit:
        raise ValueError(f"Unbalanced GL lines: DR={total_debit} CR={total_credit}")
    if total_debit <= 0:
        raise ValueError("Total voucher amount must be > 0")

    return total_debit, total_credit


def _immutable_fingerprint(*, voucher_type: str, reference_type: str, reference_id: int, date, reference_no: str, narration: str, lines: list[GLLine]) -> str:
    """Stable hash over the complete posting contract; never logs sensitive data."""
    payload = {
        "voucher_type": str(voucher_type),
        "reference_type": str(reference_type),
        "reference_id": int(reference_id),
        "date": str(date),
        "reference_no": str(reference_no or ""),
        "narration": str(narration or ""),
        "lines": [
            {
                "account_id": int(line.account.id),
                "party_id": line.party_id,
                "debit": str(_to_decimal(line.debit)),
                "credit": str(_to_decimal(line.credit)),
                "description": str(line.description or ""),
            }
            for line in lines
        ],
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def post_immutable_gl_transaction(
    *,
    owner,
    voucher_type: str,
    reference_type: str,
    reference_id: int,
    date,
    reference_no: str = "",
    narration: str = "",
    lines: list[GLLine],
    posted_by=None,
) -> LedgerTransaction:
    """Create an immutable, balanced journal or return the exact idempotent retry.

    This intentionally does not alter legacy ``sync_gl_transaction`` records.
    """
    total_debit, total_credit = _validate_gl_lines(lines)
    if posted_by is not None and getattr(posted_by, "id", None) != owner.id:
        raise ImmutablePostingError("The posting actor must belong to the same tenant.")
    for line in lines:
        if getattr(line.account, "owner_id", None) != owner.id:
            raise ImmutablePostingError("All GL accounts must belong to the journal tenant.")
        if line.party_id:
            from khataapp.models import Party

            party = Party.objects.filter(id=line.party_id, owner_id=owner.id).first()
            if not party:
                raise ImmutablePostingError("The GL party must belong to the journal tenant.")
    fingerprint = _immutable_fingerprint(
        voucher_type=voucher_type,
        reference_type=reference_type,
        reference_id=reference_id,
        date=date,
        reference_no=reference_no,
        narration=narration,
        lines=lines,
    )
    with transaction.atomic():
        existing = LedgerTransaction.objects.select_for_update().filter(
            owner=owner,
            voucher_type=voucher_type,
            reference_type=reference_type,
            reference_id=reference_id,
        ).first()
        if existing:
            evidence = ImmutableJournalPosting.objects.select_for_update().filter(transaction=existing).first()
            if not evidence:
                raise ImmutablePostingError("Source already has a legacy journal; immutable posting will not overwrite it.")
            if evidence.fingerprint != fingerprint:
                raise ImmutablePostingError("Immutable journal retry does not match the original posting.")
            return existing

        txn = LedgerTransaction.objects.create(
            owner=owner,
            voucher_type=voucher_type,
            reference_type=reference_type,
            reference_id=reference_id,
            date=date,
            reference_no=reference_no or "",
            narration=narration or "",
            total_debit=total_debit,
            total_credit=total_credit,
        )
        LedgerEntry.objects.bulk_create([
            LedgerEntry(
                transaction=txn,
                account=line.account,
                party_id=line.party_id,
                line_no=index,
                description=(line.description or "")[:255],
                debit=_to_decimal(line.debit),
                credit=_to_decimal(line.credit),
            )
            for index, line in enumerate(lines, start=1)
        ])
        ImmutableJournalPosting.objects.create(
            transaction=txn,
            owner=owner,
            source_type=reference_type,
            source_id=reference_id,
            fingerprint=fingerprint,
            posted_by=posted_by,
        )
    return txn


def reverse_immutable_gl_transaction(*, owner, transaction_id: int, reason: str, created_by=None) -> LedgerTransaction:
    """Create exactly one inverse journal; the original evidence remains intact."""
    reason = (reason or "").strip()
    if not reason:
        raise ImmutablePostingError("A reversal reason is required.")
    if created_by is not None and getattr(created_by, "id", None) != owner.id:
        raise ImmutablePostingError("The reversal actor must belong to the same tenant.")
    with transaction.atomic():
        original = LedgerTransaction.objects.select_for_update().filter(id=transaction_id, owner=owner).first()
        if not original or not ImmutableJournalPosting.objects.filter(transaction=original, owner=owner).exists():
            raise ImmutablePostingError("Only an immutable journal owned by this tenant can be reversed.")
        reversal, created = JournalReversal.objects.select_for_update().get_or_create(
            original_transaction=original,
            defaults={"owner": owner, "reason": reason[:500], "created_by": created_by},
        )
        if not created:
            if reversal.owner_id != owner.id:
                raise ImmutablePostingError("Cross-tenant reversal access denied.")
            if reversal.reversal_transaction_id:
                return reversal.reversal_transaction

        inverse_lines = [
            GLLine(
                account=entry.account,
                debit=_to_decimal(entry.credit),
                credit=_to_decimal(entry.debit),
                description=f"Reversal: {entry.description}"[:255],
                party_id=entry.party_id,
            )
            for entry in original.entries.select_related("account").order_by("line_no", "id")
        ]
        reverse_txn = post_immutable_gl_transaction(
            owner=owner,
            voucher_type=LedgerTransaction.VoucherType.JOURNAL,
            reference_type="ledger.JournalReversal",
            reference_id=reversal.id,
            date=timezone.localdate(),
            reference_no=f"REV-{original.id}",
            narration=f"Reversal of journal #{original.id}: {reason}",
            lines=inverse_lines,
            posted_by=created_by,
        )
        reversal.reversal_transaction = reverse_txn
        reversal.save(update_fields=["reversal_transaction"])
        return reverse_txn


def sync_gl_transaction(
    *,
    owner,
    voucher_type: str,
    reference_type: str,
    reference_id: int,
    date,
    reference_no: str = "",
    narration: str = "",
    lines: list[GLLine],
) -> LedgerTransaction:
    # Check closed financial period guard
    if owner and date:
        closed_period = FinancialPeriod.objects.filter(
            owner=owner,
            start_date__lte=date,
            end_date__gte=date,
            status=FinancialPeriod.CloseStatus.CLOSED,
        ).first()
        if closed_period:
            raise ValueError(
                f"Cannot post accounting transaction into closed financial period '{closed_period.name}' "
                f"({closed_period.start_date} to {closed_period.end_date}). Authorized reopening required."
            )

    total_debit, total_credit = _validate_gl_lines(lines)

    with transaction.atomic():
        sqlite_acquire_write_lock(
            LedgerTransaction,
            {
                "owner": owner,
                "voucher_type": voucher_type,
                "reference_type": reference_type,
                "reference_id": reference_id,
            },
            noop_update={"voucher_type": F("voucher_type")},
        )
        txn = (
            LedgerTransaction.objects.select_for_update()
            .filter(
                owner=owner,
                voucher_type=voucher_type,
                reference_type=reference_type,
                reference_id=reference_id,
            )
            .first()
        )
        created = False
        if not txn:
            try:
                with transaction.atomic():
                    txn = LedgerTransaction.objects.create(
                        owner=owner,
                        voucher_type=voucher_type,
                        reference_type=reference_type,
                        reference_id=reference_id,
                        date=date,
                        reference_no=reference_no or "",
                        narration=narration or "",
                        total_debit=total_debit,
                        total_credit=total_credit,
                    )
                created = True
            except IntegrityError:
                txn = LedgerTransaction.objects.select_for_update().get(
                    owner=owner,
                    voucher_type=voucher_type,
                    reference_type=reference_type,
                    reference_id=reference_id,
                )

        if not created:
            LedgerTransaction.objects.filter(id=txn.id).update(
                date=date,
                reference_no=reference_no or "",
                narration=narration or "",
                total_debit=total_debit,
                total_credit=total_credit,
            )
            txn.date = date
            txn.reference_no = reference_no or ""
            txn.narration = narration or ""
            txn.total_debit = total_debit
            txn.total_credit = total_credit

        # Replace lines (idempotent sync)
        LedgerEntry.objects.filter(transaction=txn).delete()

        entries = []
        for idx, line in enumerate(lines, start=1):
            entries.append(
                LedgerEntry(
                    transaction=txn,
                    account=line.account,
                    party_id=line.party_id,
                    line_no=idx,
                    description=(line.description or "")[:255],
                    debit=_to_decimal(line.debit),
                    credit=_to_decimal(line.credit),
                )
            )
        LedgerEntry.objects.bulk_create(entries)

        # Schedule tenant-scoped real-time event ONLY after the transaction commits.
        event_payload = {
            "voucher_type": str(txn.voucher_type),
            "reference_no": str(txn.reference_no),
            "total_debit": str(txn.total_debit),
            "total_credit": str(txn.total_credit),
            "date": str(txn.date),
        }
        tenant_id = getattr(owner, "id", None) or getattr(owner, "pk", None)
        txn_id = txn.id

        def _publish_after_commit():
            try:
                from realtime.services.publisher import publish_tenant_erp_event
                publish_tenant_erp_event(
                    tenant_id=tenant_id,
                    event_type="ledger.voucher_posted",
                    entity_type="voucher",
                    entity_id=txn_id,
                    action="posted",
                    payload=event_payload,
                )
            except Exception:
                pass

        try:
            transaction.on_commit(_publish_after_commit)
        except Exception:
            _publish_after_commit()

    return txn


def void_gl_transaction(*, owner, voucher_type: str, reference_type: str, reference_id: int) -> None:
    with transaction.atomic():
        txn = LedgerTransaction.objects.select_for_update().filter(
            owner=owner,
            voucher_type=voucher_type,
            reference_type=reference_type,
            reference_id=reference_id,
        ).first()
        if not txn:
            return
        if ImmutableJournalPosting.objects.filter(transaction=txn).exists():
            reverse_immutable_gl_transaction(
                owner=owner,
                transaction_id=txn.id,
                reason="Source-document void",
            )
            return
        # Compatibility for historical journals that predate the immutable contract.
        txn.delete()


# -----------------------------
# Posting Primitives (Stock)
# -----------------------------

@dataclass(frozen=True)
class StockLine:
    product_id: int
    movement: str
    quantity: Decimal
    date: date
    reference_line_id: int | None = None
    warehouse_id: int | None = None


def sync_stock_ledger(*, owner, reference_type: str, reference_id: int, lines: list[StockLine]) -> None:
    prepared: list[StockLedger] = []
    for line in lines:
        qty = _to_decimal(line.quantity)
        if qty <= 0:
            raise ValueError("Stock quantity must be > 0")

        movement = (line.movement or "").lower()
        if movement not in {StockLedger.Movement.IN, StockLedger.Movement.OUT}:
            raise ValueError("movement must be 'in' or 'out'")

        prepared.append(
            StockLedger(
                owner=owner,
                date=line.date,
                product_id=line.product_id,
                warehouse_id=line.warehouse_id,
                movement=movement,
                quantity_in=qty if movement == StockLedger.Movement.IN else Decimal("0.00"),
                quantity_out=qty if movement == StockLedger.Movement.OUT else Decimal("0.00"),
                reference_type=reference_type,
                reference_id=reference_id,
                reference_line_id=line.reference_line_id,
            )
        )

    with transaction.atomic():
        StockLedger.objects.filter(owner=owner, reference_type=reference_type, reference_id=reference_id).delete()
        if prepared:
            StockLedger.objects.bulk_create(prepared)


def void_stock_ledger(*, owner, reference_type: str, reference_id: int) -> None:
    with transaction.atomic():
        if LedgerTransaction.objects.filter(
            owner=owner,
            reference_type=reference_type,
            reference_id=reference_id,
            immutable_posting__isnull=False,
        ).exists():
            raise ImmutablePostingError(
                "Stock evidence for an immutable journal cannot be deleted; post an approved stock reversal instead."
            )
        StockLedger.objects.filter(owner=owner, reference_type=reference_type, reference_id=reference_id).delete()


# -----------------------------
# Source Document Posting (Public)
# -----------------------------

def post_invoice(invoice_id: int) -> None:
    from commerce.models import Invoice, OrderItem  # local import to avoid cycles

    invoice = (
        Invoice.objects.select_related("order", "order__party", "order__owner")
        .filter(id=invoice_id)
        .first()
    )
    if not invoice or not getattr(invoice, "order", None):
        return

    order = invoice.order
    party = getattr(order, "party", None)
    owner = getattr(order, "owner", None) or getattr(party, "owner", None)
    if not owner or not party:
        return

    party_owner_id = getattr(party, "owner_id", None)
    if party_owner_id and owner and int(party_owner_id) != int(owner.id):
        logger.warning(
            "Skipping commerce.Invoice post_invoice(invoice_id=%s): cross-tenant owner mismatch (order_owner=%s, party_owner=%s)",
            invoice.id,
            owner.id,
            party_owner_id,
        )
        return

    order_type = (getattr(order, "order_type", "") or "").upper()
    is_sale = order_type == "SALE"
    is_purchase = order_type == "PURCHASE"
    if not (is_sale or is_purchase):
        return

    if is_purchase:
        try:
            from procurement.models import GoodsReceiptNote, PurchaseDraft, PurchaseInvoice

            is_step10_11_governed = (
                GoodsReceiptNote.objects.filter(owner=owner, purchase_order_id=order.id).exists()
                or PurchaseInvoice.objects.filter(owner=owner, order_id=order.id).exists()
                or PurchaseDraft.objects.filter(owner=owner, created_order_id=order.id).exists()
            )
            if is_step10_11_governed:
                logger.info(
                    "Skipping legacy commerce.Invoice post_invoice(invoice_id=%s) for Step 10/11-governed PO #%s (owner=%s)",
                    invoice.id,
                    order.id,
                    owner.id,
                )
                return
        except Exception:
            logger.exception("Failed Step 10/11 governance check in post_invoice(invoice_id=%s)", invoice.id)
            return

    # Wrap GL + Stock posting inside ONE atomic transaction so partial state never survives.
    def _post_invoice_atomic() -> None:
        with transaction.atomic():
            sqlite_acquire_write_lock(Invoice, {"id": invoice.id}, noop_update={"status": F("status")})
            locked_inv = (
                Invoice.objects.select_for_update()
                .select_related("order", "order__party", "order__owner")
                .filter(id=invoice.id)
                .first()
            )
            if not locked_inv or not getattr(locked_inv, "order", None):
                return

            keep_voucher_type = (
                LedgerTransaction.VoucherType.SALES_INVOICE
                if is_sale
                else LedgerTransaction.VoucherType.PURCHASE_INVOICE
            )
            LedgerTransaction.objects.filter(
                owner=owner,
                reference_type="commerce.Invoice",
                reference_id=locked_inv.id,
                voucher_type__in=[
                    LedgerTransaction.VoucherType.SALES_INVOICE,
                    LedgerTransaction.VoucherType.PURCHASE_INVOICE,
                ],
            ).exclude(voucher_type=keep_voucher_type).delete()

            if getattr(locked_inv, "status", "") == "cancelled":
                void_gl_transaction(
                    owner=owner,
                    voucher_type=keep_voucher_type,
                    reference_type="commerce.Invoice",
                    reference_id=locked_inv.id,
                )
                void_stock_ledger(owner=owner, reference_type="commerce.Invoice", reference_id=locked_inv.id)
                return

            locked_order = locked_inv.order
            total_amount = _to_decimal(getattr(locked_inv, "amount", None))
            tax_amount = _to_decimal(getattr(locked_order, "tax_amount", None))
            tax_percent = _to_decimal(getattr(locked_order, "tax_percent", None))
            gst_type = (getattr(locked_inv, "gst_type", "") or "").upper()

            if gst_type != "GST":
                tax_amount = Decimal("0.00")

            taxable_amount = total_amount - tax_amount
            if taxable_amount < 0:
                taxable_amount = total_amount

            party_ac = get_or_create_party_account(owner, party)
            if not party_ac:
                return

            date_val = getattr(locked_inv, "created_at", None)
            voucher_date = (date_val.date() if hasattr(date_val, "date") else timezone.now().date())

            if is_sale:
                sales_ac = get_or_create_system_account(owner, "SALES")
                gst_ac = get_or_create_gst_account(owner, "output", tax_percent if tax_amount > 0 else None)

                lines = [
                    GLLine(account=party_ac, debit=total_amount, credit=Decimal("0.00"), party_id=party.id, description=f"{party.name}"),
                    GLLine(account=sales_ac, debit=Decimal("0.00"), credit=taxable_amount, description="Sales"),
                ]
                if tax_amount > 0:
                    lines.append(GLLine(account=gst_ac, debit=Decimal("0.00"), credit=tax_amount, description="Output GST"))

                sync_gl_transaction(
                    owner=owner,
                    voucher_type=keep_voucher_type,
                    reference_type="commerce.Invoice",
                    reference_id=locked_inv.id,
                    reference_no=getattr(locked_inv, "number", "") or f"INV-{locked_inv.id}",
                    date=voucher_date,
                    narration=f"Sales Invoice {getattr(locked_inv, 'number', '')}".strip(),
                    lines=lines,
                )

                items = (
                    OrderItem.objects.select_related("product")
                    .filter(order=locked_order)
                    .exclude(product__isnull=True)
                )
                stock_lines: list[StockLine] = []
                for it in items:
                    stock_lines.append(
                        StockLine(
                            product_id=it.product_id,
                            movement=StockLedger.Movement.OUT,
                            quantity=_to_decimal(it.qty),
                            date=voucher_date,
                            reference_line_id=it.id,
                            warehouse_id=getattr(locked_order, "warehouse_id", None),
                        )
                    )
                sync_stock_ledger(owner=owner, reference_type="commerce.Invoice", reference_id=locked_inv.id, lines=stock_lines)

            else:
                purchase_ac = get_or_create_system_account(owner, "PURCHASE")
                gst_ac = get_or_create_gst_account(owner, "input", tax_percent if tax_amount > 0 else None)

                lines = [
                    GLLine(account=purchase_ac, debit=taxable_amount, credit=Decimal("0.00"), description="Purchase"),
                ]
                if tax_amount > 0:
                    lines.append(GLLine(account=gst_ac, debit=tax_amount, credit=Decimal("0.00"), description="Input GST"))
                lines.append(
                    GLLine(account=party_ac, debit=Decimal("0.00"), credit=total_amount, party_id=party.id, description=f"{party.name}")
                )

                sync_gl_transaction(
                    owner=owner,
                    voucher_type=keep_voucher_type,
                    reference_type="commerce.Invoice",
                    reference_id=locked_inv.id,
                    reference_no=getattr(locked_inv, "number", "") or f"PINV-{locked_inv.id}",
                    date=voucher_date,
                    narration=f"Purchase Invoice {getattr(locked_inv, 'number', '')}".strip(),
                    lines=lines,
                )

                items = (
                    OrderItem.objects.select_related("product")
                    .filter(order=locked_order)
                    .exclude(product__isnull=True)
                )
                stock_lines = []
                for it in items:
                    stock_lines.append(
                        StockLine(
                            product_id=it.product_id,
                            movement=StockLedger.Movement.IN,
                            quantity=_to_decimal(it.qty),
                            date=voucher_date,
                            reference_line_id=it.id,
                            warehouse_id=getattr(locked_order, "warehouse_id", None),
                        )
                    )
                sync_stock_ledger(owner=owner, reference_type="commerce.Invoice", reference_id=locked_inv.id, lines=stock_lines)

    run_with_sqlite_lock_retry(_post_invoice_atomic)


def post_payment(payment_id: int) -> None:
    from commerce.models import Payment

    payment = (
        Payment.objects.select_related("invoice", "invoice__order", "invoice__order__party", "invoice__order__owner")
        .filter(id=payment_id)
        .first()
    )
    if not payment or not getattr(payment, "invoice", None) or not getattr(payment.invoice, "order", None):
        return

    if getattr(payment, "is_deleted", False):
        invoice = payment.invoice
        order = invoice.order
        party = getattr(order, "party", None)
        owner = getattr(order, "owner", None) or getattr(party, "owner", None)
        if not owner:
            return
        LedgerTransaction.objects.filter(
            owner=owner,
            reference_type="commerce.Payment",
            reference_id=payment.id,
            voucher_type__in=[LedgerTransaction.VoucherType.RECEIPT, LedgerTransaction.VoucherType.PAYMENT, LedgerTransaction.VoucherType.CREDIT_NOTE],
        ).delete()
        return

    invoice = payment.invoice
    order = invoice.order
    party = getattr(order, "party", None)
    owner = getattr(order, "owner", None) or getattr(party, "owner", None)
    if not owner or not party:
        return

    signed_amount = _to_decimal(getattr(payment, "amount", None))
    if signed_amount == 0:
        return
    amount = abs(signed_amount)
    is_refund = signed_amount < 0

    method = (getattr(payment, "method", "") or "").lower()
    cash_or_bank = "CASH" if "cash" in method else "BANK"
    cash_ac = get_or_create_system_account(owner, cash_or_bank)
    party_ac = get_or_create_party_account(owner, party)
    if not party_ac:
        return

    order_type = (getattr(order, "order_type", "") or "").upper()
    is_purchase = order_type == "PURCHASE"

    ref_no = f"{getattr(invoice, 'number', '')}-PAY".strip("-") or f"PAY-{payment.id}"
    pay_date_val = getattr(payment, "created_at", None)
    pay_date = (pay_date_val.date() if hasattr(pay_date_val, "date") else timezone.now().date())

    # If order_type ever changes, ensure we keep only one voucher type for this source.
    keep_voucher_type = (
        LedgerTransaction.VoucherType.CREDIT_NOTE if is_refund else
        (LedgerTransaction.VoucherType.PAYMENT if is_purchase else LedgerTransaction.VoucherType.RECEIPT)
    )
    LedgerTransaction.objects.filter(
        owner=owner,
        reference_type="commerce.Payment",
        reference_id=payment.id,
        voucher_type__in=[LedgerTransaction.VoucherType.RECEIPT, LedgerTransaction.VoucherType.PAYMENT, LedgerTransaction.VoucherType.CREDIT_NOTE],
    ).exclude(voucher_type=keep_voucher_type).delete()

    if is_refund and not is_purchase:
        # Customer refund: Party DR, Cash/Bank CR — the exact inverse of the
        # original sales receipt.  The negative commerce.Payment remains the
        # audit record and this credit-note voucher is idempotent by payment id.
        lines = [
            GLLine(account=party_ac, debit=amount, credit=Decimal("0.00"), party_id=party.id, description=f"Refund to {party.name}"),
            GLLine(account=cash_ac, debit=Decimal("0.00"), credit=amount, description="Customer refund"),
        ]
    elif is_refund and is_purchase:
        # Supplier refund: Cash/Bank DR, Party CR — inverse of an outgoing payment.
        lines = [
            GLLine(account=cash_ac, debit=amount, credit=Decimal("0.00"), description="Supplier refund"),
            GLLine(account=party_ac, debit=Decimal("0.00"), credit=amount, party_id=party.id, description=f"Refund from {party.name}"),
        ]
    elif not is_purchase:
        # Receipt: Cash/Bank DR To Party
        lines = [
            GLLine(account=cash_ac, debit=amount, credit=Decimal("0.00"), description="Receipt"),
            GLLine(account=party_ac, debit=Decimal("0.00"), credit=amount, party_id=party.id, description=f"{party.name}"),
        ]
        sync_gl_transaction(
            owner=owner,
            voucher_type=keep_voucher_type,
            reference_type="commerce.Payment",
            reference_id=payment.id,
            reference_no=ref_no,
            date=pay_date,
            narration=(getattr(payment, "note", "") or "").strip(),
            lines=lines,
        )

    if is_refund:
        sync_gl_transaction(
            owner=owner,
            voucher_type=keep_voucher_type,
            reference_type="commerce.Payment",
            reference_id=payment.id,
            reference_no=ref_no,
            date=pay_date,
            narration=(getattr(payment, "note", "") or "").strip(),
            lines=lines,
        )
    elif is_purchase:
        # Payment: Party DR To Cash/Bank
        lines = [
            GLLine(account=party_ac, debit=amount, credit=Decimal("0.00"), party_id=party.id, description=f"{party.name}"),
            GLLine(account=cash_ac, debit=Decimal("0.00"), credit=amount, description="Payment"),
        ]
        sync_gl_transaction(
            owner=owner,
            voucher_type=keep_voucher_type,
            reference_type="commerce.Payment",
            reference_id=payment.id,
            reference_no=ref_no,
            date=pay_date,
            narration=(getattr(payment, "note", "") or "").strip(),
            lines=lines,
        )


def post_khata_transaction(txn_id: int) -> None:
    from khataapp.models import Transaction as KhataTxn

    txn = (
        KhataTxn.objects.select_related("party")
        .filter(id=txn_id)
        .first()
    )
    if not txn or not getattr(txn, "party", None):
        return

    if getattr(txn, "is_deleted", False):
        party = txn.party
        owner = getattr(party, "owner", None)
        if not owner:
            return
        LedgerTransaction.objects.filter(
            owner=owner,
            reference_type="khataapp.Transaction",
            reference_id=txn.id,
            voucher_type__in=[LedgerTransaction.VoucherType.RECEIPT, LedgerTransaction.VoucherType.PAYMENT],
        ).delete()
        return

    party = txn.party
    owner = getattr(party, "owner", None)
    if not owner:
        return

    amount = _to_decimal(getattr(txn, "amount", None))
    if amount <= 0:
        return

    mode = (getattr(txn, "txn_mode", "") or "").lower()
    cash_or_bank = "CASH" if mode == "cash" else "BANK"
    cash_ac = get_or_create_system_account(owner, cash_or_bank)
    party_ac = get_or_create_party_account(owner, party)
    if not party_ac:
        return

    txn_type = (getattr(txn, "txn_type", "") or "").lower()
    ref_no = f"TXN-{txn.id}"
    txn_date = getattr(txn, "date", None) or timezone.now().date()
    narration = (getattr(txn, "notes", "") or "").strip()

    keep_voucher_type = (
        LedgerTransaction.VoucherType.RECEIPT if txn_type == "credit" else LedgerTransaction.VoucherType.PAYMENT
    )
    LedgerTransaction.objects.filter(
        owner=owner,
        reference_type="khataapp.Transaction",
        reference_id=txn.id,
        voucher_type__in=[LedgerTransaction.VoucherType.RECEIPT, LedgerTransaction.VoucherType.PAYMENT],
    ).exclude(voucher_type=keep_voucher_type).delete()

    if txn_type == "credit":
        # Receipt: Cash/Bank DR To Party
        lines = [
            GLLine(account=cash_ac, debit=amount, credit=Decimal("0.00"), description="Receipt"),
            GLLine(account=party_ac, debit=Decimal("0.00"), credit=amount, party_id=party.id, description=f"{party.name}"),
        ]
        sync_gl_transaction(
            owner=owner,
            voucher_type=keep_voucher_type,
            reference_type="khataapp.Transaction",
            reference_id=txn.id,
            reference_no=ref_no,
            date=txn_date,
            narration=narration,
            lines=lines,
        )
    elif txn_type == "debit":
        # Payment: Party DR To Cash/Bank
        lines = [
            GLLine(account=party_ac, debit=amount, credit=Decimal("0.00"), party_id=party.id, description=f"{party.name}"),
            GLLine(account=cash_ac, debit=Decimal("0.00"), credit=amount, description="Payment"),
        ]
        sync_gl_transaction(
            owner=owner,
            voucher_type=keep_voucher_type,
            reference_type="khataapp.Transaction",
            reference_id=txn.id,
            reference_no=ref_no,
            date=txn_date,
            narration=narration,
            lines=lines,
        )


def post_expense(expense_id: int) -> None:
    from accounts.models import Expense

    expense = Expense.objects.select_related("category", "created_by").filter(id=expense_id).first()
    if not expense or not getattr(expense, "created_by", None):
        return

    owner = expense.created_by
    amount = _to_decimal(getattr(expense, "amount_paid", None))
    if amount <= 0:
        return

    expense_ac = get_or_create_expense_account(owner, getattr(expense, "category", None))
    cash_ac = get_or_create_system_account(owner, "CASH")

    exp_date = getattr(expense, "expense_date", None) or timezone.now().date()
    ref_no = getattr(expense, "expense_number", "") or f"EXP-{expense.id}"
    narration = (getattr(expense, "description", "") or "").strip()

    lines = [
        GLLine(account=expense_ac, debit=amount, credit=Decimal("0.00"), description="Expense"),
        GLLine(account=cash_ac, debit=Decimal("0.00"), credit=amount, description="Cash"),
    ]
    sync_gl_transaction(
        owner=owner,
        voucher_type=LedgerTransaction.VoucherType.EXPENSE,
        reference_type="accounts.Expense",
        reference_id=expense.id,
        reference_no=ref_no,
        date=exp_date,
        narration=narration,
        lines=lines,
    )


def post_supplier_payment(supplier_payment_id: int) -> None:
    from khataapp.models import SupplierPayment

    sp = (
        SupplierPayment.objects.select_related("supplier", "order", "order__owner", "bank_account", "bank_account__ledger_account")
        .filter(id=supplier_payment_id)
        .first()
    )
    if not sp or not getattr(sp, "supplier", None):
        return

    party = sp.supplier
    owner = getattr(sp.order, "owner", None) or getattr(party, "owner", None)
    if not owner:
        return

    # FINANCIAL INTEGRITY:
    # 1. If payment is not completed (e.g. draft, pending_approval, rejected, cancelled),
    #    ensure no GL voucher exists for it!
    # 2. For cheque payments: A cheque only reduces bank balance when it is 'cleared'!
    #    If cheque is 'pending' or 'bounced', no GL cash/bank debit voucher should exist.
    status = getattr(sp, "status", "completed")
    mode = (getattr(sp, "payment_mode", "") or "").lower()
    cheque_status = getattr(sp, "cheque_clearing_status", "cleared")

    if status != "completed" or (mode == "cheque" and cheque_status != "cleared"):
        LedgerTransaction.objects.filter(
            owner=owner,
            reference_type="khataapp.SupplierPayment",
            reference_id=sp.id,
            voucher_type=LedgerTransaction.VoucherType.PAYMENT,
        ).delete()
        return

    amount = _to_decimal(getattr(sp, "amount", None))
    if amount <= 0:
        return

    mode = (getattr(sp, "payment_mode", "") or "").lower()
    
    # Priority for credited bank/cash account:
    # 1. Mapped ledger_account on linked BankAccount if disbursed from connected bank
    # 2. System CASH or BANK account
    cash_ac = None
    if sp.bank_account and sp.bank_account.ledger_account:
        cash_ac = sp.bank_account.ledger_account
    else:
        cash_or_bank = "CASH" if mode == "cash" else "BANK"
        cash_ac = get_or_create_system_account(owner, cash_or_bank)

    party_ac = get_or_create_party_account(owner, party)
    if not party_ac or not cash_ac:
        return

    sp_date = getattr(sp, "payment_date", None) or timezone.now().date()
    ref_no = f"SUPP-ADV-{sp.id}" if getattr(sp, "is_advance", False) else f"SUPP-PAY-{sp.id}"
    narration = (getattr(sp, "notes", "") or "").strip()
    if not narration and getattr(sp, "is_advance", False):
        narration = f"Advance Payment to {party.name}"
    if sp.utr_number:
        narration = f"{narration} (UTR: {sp.utr_number})".strip()

    line_desc = f"Advance Payment ({mode.upper()})" if getattr(sp, "is_advance", False) else f"Payment ({mode.upper()})"
    lines = [
        GLLine(account=party_ac, debit=amount, credit=Decimal("0.00"), party_id=party.id, description=f"{party.name}"),
        GLLine(account=cash_ac, debit=Decimal("0.00"), credit=amount, description=line_desc),
    ]

    sync_gl_transaction(
        owner=owner,
        voucher_type=LedgerTransaction.VoucherType.PAYMENT,
        reference_type="khataapp.SupplierPayment",
        reference_id=sp.id,
        reference_no=ref_no,
        date=sp_date,
        narration=narration,
        lines=lines,
    )


def post_stock_transfer(transfer_id: int) -> None:
    transfer = (
        StockTransfer.objects.select_related("from_warehouse", "to_warehouse", "owner")
        .prefetch_related("items")
        .filter(id=transfer_id)
        .first()
    )
    if not transfer:
        return

    owner = transfer.owner
    if transfer.status != StockTransfer.Status.POSTED:
        void_stock_ledger(owner=owner, reference_type="ledger.StockTransfer", reference_id=transfer.id)
        return

    lines: list[StockLine] = []
    for item in transfer.items.all():
        qty = _to_decimal(getattr(item, "quantity", None))
        if qty <= 0:
            continue
        # OUT from source
        lines.append(
            StockLine(
                product_id=item.product_id,
                movement=StockLedger.Movement.OUT,
                quantity=qty,
                date=transfer.date,
                reference_line_id=item.id,
                warehouse_id=transfer.from_warehouse_id,
            )
        )
        # IN to destination
        lines.append(
            StockLine(
                product_id=item.product_id,
                movement=StockLedger.Movement.IN,
                quantity=qty,
                date=transfer.date,
                reference_line_id=item.id,
                warehouse_id=transfer.to_warehouse_id,
            )
        )

    if not lines:
        return
    sync_stock_ledger(owner=owner, reference_type="ledger.StockTransfer", reference_id=transfer.id, lines=lines)


def post_journal_voucher(voucher_id: int) -> None:
    voucher = (
        JournalVoucher.objects.select_related("owner")
        .prefetch_related("lines", "lines__account")
        .filter(id=voucher_id)
        .first()
    )
    if not voucher:
        return

    owner = voucher.owner
    if voucher.status != JournalVoucher.Status.POSTED:
        void_gl_transaction(
            owner=owner,
            voucher_type=LedgerTransaction.VoucherType.JOURNAL,
            reference_type="ledger.JournalVoucher",
            reference_id=voucher.id,
        )
        return

    lines: list[GLLine] = []
    for line in voucher.lines.all():
        lines.append(
            GLLine(
                account=line.account,
                debit=_to_decimal(line.debit),
                credit=_to_decimal(line.credit),
                description=line.description,
                party_id=line.party_id,
            )
        )

    sync_gl_transaction(
        owner=owner,
        voucher_type=LedgerTransaction.VoucherType.JOURNAL,
        reference_type="ledger.JournalVoucher",
        reference_id=voucher.id,
        reference_no=f"JV-{voucher.id}",
        date=voucher.date,
        narration=voucher.narration,
        lines=lines,
    )


def post_return_note(note_id: int) -> None:
    from ledger.models import ReturnNote

    def _post_return_atomic() -> None:
        with transaction.atomic():
            sqlite_acquire_write_lock(ReturnNote, {"id": note_id}, noop_update={"status": F("status")})
            note = (
                ReturnNote.objects.select_for_update()
                .select_related(
                    "owner",
                    "invoice",
                    "invoice__order",
                    "invoice__order__party",
                )
                .prefetch_related("items", "items__product")
                .filter(id=note_id)
                .first()
            )
            if not note or not getattr(note, "invoice", None) or not getattr(note.invoice, "order", None):
                return

            owner = note.owner
            invoice = note.invoice
            order = invoice.order
            party = getattr(order, "party", None)
            if not owner or not party:
                return

            # Only POSTED notes generate entries; draft/cancelled remove entries
            if note.status != ReturnNote.Status.POSTED:
                LedgerTransaction.objects.filter(
                    owner=owner,
                    reference_type="ledger.ReturnNote",
                    reference_id=note.id,
                    voucher_type__in=[
                        LedgerTransaction.VoucherType.CREDIT_NOTE,
                        LedgerTransaction.VoucherType.DEBIT_NOTE,
                    ],
                ).delete()
                void_stock_ledger(owner=owner, reference_type="ledger.ReturnNote", reference_id=note.id)
                return

            order_type = (getattr(order, "order_type", "") or "").upper()
            is_sale = order_type == "SALE"
            is_purchase = order_type == "PURCHASE"
            if not (is_sale or is_purchase):
                return

            gst_type = (getattr(invoice, "gst_type", "") or "").upper()
            tax_percent = _to_decimal(getattr(order, "tax_percent", None))

            taxable_amount = _to_decimal(getattr(note, "taxable_amount", None))
            tax_amount = _to_decimal(getattr(note, "tax_amount", None))
            total_amount = _to_decimal(getattr(note, "total_amount", None))

            if gst_type != "GST":
                tax_amount = Decimal("0.00")
                total_amount = taxable_amount

            party_ac = get_or_create_party_account(owner, party)
            if not party_ac:
                return

            voucher_date = getattr(note, "date", None) or timezone.now().date()

            items = list(note.items.all())
            stock_lines: list[StockLine] = []
            for it in items:
                qty = _to_decimal(getattr(it, "quantity", None))
                if qty <= 0:
                    continue
                stock_lines.append(
                    StockLine(
                        product_id=it.product_id,
                        movement=StockLedger.Movement.IN if is_sale else StockLedger.Movement.OUT,
                        quantity=qty,
                        date=voucher_date,
                        reference_line_id=it.id,
                        warehouse_id=getattr(order, "warehouse_id", None),
                    )
                )

            if is_sale:
                sales_ac = get_or_create_system_account(owner, "SALES")
                gst_ac = get_or_create_gst_account(owner, "output", tax_percent if tax_amount > 0 else None)
                lines = [
                    GLLine(account=sales_ac, debit=taxable_amount, credit=Decimal("0.00"), description="Sales Return"),
                ]
                if tax_amount > 0:
                    lines.append(GLLine(account=gst_ac, debit=tax_amount, credit=Decimal("0.00"), description="Output GST Reversal"))
                lines.append(
                    GLLine(account=party_ac, debit=Decimal("0.00"), credit=total_amount, party_id=party.id, description=f"{party.name}")
                )

                sync_gl_transaction(
                    owner=owner,
                    voucher_type=LedgerTransaction.VoucherType.CREDIT_NOTE,
                    reference_type="ledger.ReturnNote",
                    reference_id=note.id,
                    reference_no=f"CN-{note.id}",
                    date=voucher_date,
                    narration=(getattr(note, "narration", "") or "").strip() or f"Credit Note for {getattr(invoice, 'number', '')}".strip(),
                    lines=lines,
                )

            else:
                purchase_ac = get_or_create_system_account(owner, "PURCHASE")
                gst_ac = get_or_create_gst_account(owner, "input", tax_percent if tax_amount > 0 else None)
                lines = [
                    GLLine(account=party_ac, debit=total_amount, credit=Decimal("0.00"), party_id=party.id, description=f"{party.name}"),
                ]
                lines.append(GLLine(account=purchase_ac, debit=Decimal("0.00"), credit=taxable_amount, description="Purchase Return"))
                if tax_amount > 0:
                    lines.append(GLLine(account=gst_ac, debit=Decimal("0.00"), credit=tax_amount, description="Input GST Reversal"))

                sync_gl_transaction(
                    owner=owner,
                    voucher_type=LedgerTransaction.VoucherType.DEBIT_NOTE,
                    reference_type="ledger.ReturnNote",
                    reference_id=note.id,
                    reference_no=f"DN-{note.id}",
                    date=voucher_date,
                    narration=(getattr(note, "narration", "") or "").strip() or f"Debit Note for {getattr(invoice, 'number', '')}".strip(),
                    lines=lines,
                )

            if stock_lines:
                sync_stock_ledger(owner=owner, reference_type="ledger.ReturnNote", reference_id=note.id, lines=stock_lines)

    run_with_sqlite_lock_retry(_post_return_atomic)


# -----------------------------
# Signal-friendly scheduling
# -----------------------------

def schedule_on_commit(func, *args, **kwargs) -> None:
    """
    Ensure posting runs after DB commit.

    Signals can fire inside an outer atomic() block; on_commit makes sure we see consistent data.
    Failures are recorded via `record_posting_failure()` so they are never silently hidden.
    """
    def _run():
        try:
            func(*args, **kwargs)
        except Exception as exc:
            src_id = args[0] if args and isinstance(args[0], int) else None
            cb_name = getattr(func, "__name__", str(func))
            owner = None
            try:
                if cb_name == "post_invoice" and src_id:
                    from commerce.models import Invoice
                    inv = Invoice.objects.select_related("order").filter(id=src_id).first()
                    owner = getattr(getattr(inv, "order", None), "owner", None)
                elif cb_name == "post_supplier_payment" and src_id:
                    from khataapp.models import SupplierPayment
                    sp = SupplierPayment.objects.select_related("supplier").filter(id=src_id).first()
                    owner = getattr(getattr(sp, "supplier", None), "owner", None)
                elif cb_name == "post_return_note" and src_id:
                    from ledger.models import ReturnNote
                    rn = ReturnNote.objects.select_related("owner").filter(id=src_id).first()
                    owner = getattr(rn, "owner", None)
            except Exception:
                owner = None
            record_posting_failure(f"on_commit:{cb_name}", src_id, exc, owner=owner)
            logger.exception("ERP posting callback failed: %s", cb_name)

    try:
        transaction.on_commit(_run)
    except Exception:
        # If there is no active transaction (or on_commit unavailable), run immediately.
        _run()
