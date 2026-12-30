from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from commerce.models import CreditNote, Invoice
from ledger.models import LedgerAccount, LedgerEntry, LedgerTransaction


TWO_PLACES = Decimal("0.01")


def _to_decimal(value) -> Decimal:
    if value is None or value == "":
        return Decimal("0.00")
    if isinstance(value, float):
        raise ValidationError("Floating-point values are not permitted for financial amounts.")
    try:
        return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    except Exception as exc:
        raise ValidationError(f"Invalid decimal amount: {value}") from exc


def generate_credit_note_number(owner) -> str:
    year = timezone.now().year
    prefix = f"CN-{year}-"
    existing_count = CreditNote.objects.filter(owner=owner, number__startswith=prefix).count()
    seq = existing_count + 1
    candidate = f"{prefix}{seq:04d}"
    while CreditNote.objects.filter(owner=owner, number=candidate).exists():
        seq += 1
        candidate = f"{prefix}{seq:04d}"
    return candidate


def _get_or_create_account(owner, name: str, account_type: str, code: str) -> LedgerAccount:
    acc, _ = LedgerAccount.objects.get_or_create(
        owner=owner,
        name=name,
        defaults={
            "account_type": account_type,
            "code": code,
            "is_system": True,
        },
    )
    return acc


def validate_credit_note_against_invoice(
    *,
    owner,
    party,
    invoice: Optional[Invoice],
    amount: Decimal,
    tax_amount: Decimal,
    exclude_note_id: Optional[int] = None,
) -> None:
    if amount <= Decimal("0.00"):
        raise ValidationError("Credit Note amount must be greater than 0.00.")
    if tax_amount < Decimal("0.00"):
        raise ValidationError("Tax amount cannot be negative.")
    if party.owner_id != owner.id:
        raise ValidationError("Selected party does not belong to your account.")

    if invoice is None:
        return

    invoice_owner_id = invoice.order.owner_id if invoice.order_id else None
    if invoice_owner_id != owner.id:
        raise ValidationError("Selected invoice does not belong to your account.")

    if invoice.order and getattr(invoice.order, "status", "").lower() == "cancelled":
        raise ValidationError("Cannot create a Credit Note against a cancelled invoice.")

    if invoice.order and invoice.order.party_id and invoice.order.party_id != party.id:
        raise ValidationError("Selected party does not match the invoice's party.")

    total_credit = amount + tax_amount
    existing_qs = CreditNote.objects.filter(
        owner=owner,
        invoice=invoice,
    ).exclude(status__in=["rejected", "cancelled"])
    if exclude_note_id:
        existing_qs = existing_qs.exclude(id=exclude_note_id)

    agg = existing_qs.aggregate(
        total_amt=Sum("amount"),
        total_tax=Sum("tax_amount"),
    )
    already_credited = (agg["total_amt"] or Decimal("0.00")) + (agg["total_tax"] or Decimal("0.00"))
    invoice_total = _to_decimal(invoice.amount)
    if already_credited + total_credit > invoice_total:
        raise ValidationError(
            f"Total credited ({already_credited + total_credit}) exceeds invoice amount ({invoice_total})."
        )


@transaction.atomic
def create_credit_note(
    *,
    owner,
    party,
    invoice: Optional[Invoice] = None,
    amount,
    tax_amount=Decimal("0.00"),
    reason: str = "",
    number: Optional[str] = None,
) -> CreditNote:
    dec_amount = _to_decimal(amount)
    dec_tax = _to_decimal(tax_amount)
    validate_credit_note_against_invoice(
        owner=owner,
        party=party,
        invoice=invoice,
        amount=dec_amount,
        tax_amount=dec_tax,
    )
    cn_number = (number or "").strip() or generate_credit_note_number(owner)
    if CreditNote.objects.filter(owner=owner, number=cn_number).exists():
        raise ValidationError(f"Credit Note number '{cn_number}' already exists.")

    return CreditNote.objects.create(
        owner=owner,
        party=party,
        invoice=invoice,
        number=cn_number,
        amount=dec_amount,
        tax_amount=dec_tax,
        reason=(reason or "").strip()[:255],
        status="draft",
    )


@transaction.atomic
def submit_credit_note(credit_note: CreditNote, actor) -> CreditNote:
    if credit_note.owner_id != actor.id:
        raise ValidationError("You do not have permission to submit this Credit Note.")
    if credit_note.status != "draft":
        raise ValidationError(f"Only draft Credit Notes can be submitted (current: {credit_note.status}).")
    credit_note.status = "submitted"
    credit_note.save(update_fields=["status"])
    return credit_note


@transaction.atomic
def approve_credit_note(credit_note: CreditNote, actor) -> tuple[CreditNote, LedgerTransaction]:
    if credit_note.owner_id != actor.id:
        raise ValidationError("You do not have permission to approve this Credit Note.")
    if credit_note.status not in ("draft", "submitted"):
        raise ValidationError(f"Cannot approve Credit Note in '{credit_note.status}' status.")

    validate_credit_note_against_invoice(
        owner=credit_note.owner,
        party=credit_note.party,
        invoice=credit_note.invoice,
        amount=credit_note.amount,
        tax_amount=credit_note.tax_amount,
        exclude_note_id=credit_note.id,
    )

    credit_note.status = "approved"
    credit_note.save(update_fields=["status"])

    gl_txn = post_credit_note_to_ledger(credit_note)
    return credit_note, gl_txn


@transaction.atomic
def post_credit_note_to_ledger(credit_note: CreditNote) -> LedgerTransaction:
    """
    Idempotently posts balanced double-entry LedgerEntry rows for an approved CreditNote.
    Financial-only adjustment: does NOT modify Stock or StockLedger.
    """
    existing = LedgerTransaction.objects.filter(
        owner=credit_note.owner,
        voucher_type=LedgerTransaction.VoucherType.CREDIT_NOTE,
        reference_type="CreditNote",
        reference_id=credit_note.id,
    ).first()
    if existing:
        return existing

    net_total = credit_note.amount + credit_note.tax_amount
    sales_return_acc = _get_or_create_account(
        credit_note.owner,
        "Sales Returns & Allowances",
        LedgerAccount.AccountType.EXPENSE,
        "4100",
    )
    ar_acc = _get_or_create_account(
        credit_note.owner,
        "Accounts Receivable",
        LedgerAccount.AccountType.ASSET,
        "1200",
    )

    gl_txn = LedgerTransaction.objects.create(
        owner=credit_note.owner,
        voucher_type=LedgerTransaction.VoucherType.CREDIT_NOTE,
        date=timezone.now().date(),
        reference_type="CreditNote",
        reference_id=credit_note.id,
        reference_no=credit_note.number,
        narration=f"Credit Note {credit_note.number} for {credit_note.party.name}: {credit_note.reason}".strip(),
        total_debit=net_total,
        total_credit=net_total,
    )

    line_no = 1
    LedgerEntry.objects.create(
        transaction=gl_txn,
        account=sales_return_acc,
        party=None,
        line_no=line_no,
        description=f"Credit Note {credit_note.number} (Base)",
        debit=credit_note.amount,
        credit=Decimal("0.00"),
    )
    line_no += 1

    if credit_note.tax_amount > Decimal("0.00"):
        tax_acc = _get_or_create_account(
            credit_note.owner,
            "Output Tax Payable",
            LedgerAccount.AccountType.LIABILITY,
            "2200",
        )
        LedgerEntry.objects.create(
            transaction=gl_txn,
            account=tax_acc,
            party=None,
            line_no=line_no,
            description=f"Credit Note {credit_note.number} (Tax)",
            debit=credit_note.tax_amount,
            credit=Decimal("0.00"),
        )
        line_no += 1

    LedgerEntry.objects.create(
        transaction=gl_txn,
        account=ar_acc,
        party=credit_note.party,
        line_no=line_no,
        description=f"Credit Note {credit_note.number} - {credit_note.party.name}",
        debit=Decimal("0.00"),
        credit=net_total,
    )

    return gl_txn


@transaction.atomic
def reject_credit_note(credit_note: CreditNote, actor, reason: str = "") -> CreditNote:
    if credit_note.owner_id != actor.id:
        raise ValidationError("You do not have permission to reject this Credit Note.")
    if credit_note.status not in ("draft", "submitted"):
        raise ValidationError(f"Cannot reject Credit Note in '{credit_note.status}' status.")
    credit_note.status = "rejected"
    if reason:
        credit_note.reason = f"{credit_note.reason} [Rejected: {reason}]".strip()[:255]
    credit_note.save(update_fields=["status", "reason"])
    return credit_note


@transaction.atomic
def cancel_credit_note(credit_note: CreditNote, actor, reason: str = "") -> CreditNote:
    if credit_note.owner_id != actor.id:
        raise ValidationError("You do not have permission to cancel this Credit Note.")
    if credit_note.status == "cancelled":
        raise ValidationError("Credit Note is already cancelled.")

    was_approved = credit_note.status == "approved"
    credit_note.status = "cancelled"
    if reason:
        credit_note.reason = f"{credit_note.reason} [Cancelled: {reason}]".strip()[:255]
    credit_note.save(update_fields=["status", "reason"])

    if was_approved:
        reverse_credit_note_ledger(credit_note, reason=reason)
    return credit_note


@transaction.atomic
def reverse_credit_note_ledger(credit_note: CreditNote, reason: str = "") -> Optional[LedgerTransaction]:
    original = LedgerTransaction.objects.filter(
        owner=credit_note.owner,
        voucher_type=LedgerTransaction.VoucherType.CREDIT_NOTE,
        reference_type="CreditNote",
        reference_id=credit_note.id,
    ).first()
    if not original:
        return None

    existing_rev = LedgerTransaction.objects.filter(
        owner=credit_note.owner,
        voucher_type=LedgerTransaction.VoucherType.JOURNAL,
        reference_type="CreditNoteReversal",
        reference_id=credit_note.id,
    ).first()
    if existing_rev:
        return existing_rev

    rev_txn = LedgerTransaction.objects.create(
        owner=credit_note.owner,
        voucher_type=LedgerTransaction.VoucherType.JOURNAL,
        date=timezone.now().date(),
        reference_type="CreditNoteReversal",
        reference_id=credit_note.id,
        reference_no=f"REV-{credit_note.number}",
        narration=f"Reversal of Credit Note {credit_note.number}: {reason}".strip(),
        total_debit=original.total_credit,
        total_credit=original.total_debit,
    )

    for idx, entry in enumerate(original.entries.all().order_by("line_no"), start=1):
        LedgerEntry.objects.create(
            transaction=rev_txn,
            account=entry.account,
            party=entry.party,
            line_no=idx,
            description=f"Reversal: {entry.description}",
            debit=entry.credit,
            credit=entry.debit,
        )

    return rev_txn
