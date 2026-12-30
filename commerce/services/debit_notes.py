from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from commerce.models import DebitNote, Order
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


def generate_debit_note_number(owner) -> str:
    year = timezone.now().year
    prefix = f"DN-{year}-"
    existing_count = DebitNote.objects.filter(owner=owner, number__startswith=prefix).count()
    seq = existing_count + 1
    candidate = f"{prefix}{seq:04d}"
    while DebitNote.objects.filter(owner=owner, number=candidate).exists():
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


def validate_debit_note_against_order(
    *,
    owner,
    party,
    order: Optional[Order],
    amount: Decimal,
    tax_amount: Decimal,
    exclude_note_id: Optional[int] = None,
) -> None:
    if amount <= Decimal("0.00"):
        raise ValidationError("Debit Note amount must be greater than 0.00.")
    if tax_amount < Decimal("0.00"):
        raise ValidationError("Tax amount cannot be negative.")
    if party.owner_id != owner.id:
        raise ValidationError("Selected party does not belong to your account.")

    if order is None:
        return

    if order.owner_id != owner.id:
        raise ValidationError("Selected order does not belong to your account.")

    if getattr(order, "status", "").lower() == "cancelled":
        raise ValidationError("Cannot create a Debit Note against a cancelled order.")

    if order.party_id and order.party_id != party.id:
        raise ValidationError("Selected party does not match the order's party.")

    total_debit = amount + tax_amount
    existing_qs = DebitNote.objects.filter(
        owner=owner,
        order=order,
    ).exclude(status__in=["rejected", "cancelled"])
    if exclude_note_id:
        existing_qs = existing_qs.exclude(id=exclude_note_id)

    agg = existing_qs.aggregate(
        total_amt=Sum("amount"),
        total_tax=Sum("tax_amount"),
    )
    already_debited = (agg["total_amt"] or Decimal("0.00")) + (agg["total_tax"] or Decimal("0.00"))
    order_total = _to_decimal(getattr(order, "grand_total", None) or getattr(order, "total", None) or Decimal("0.00"))
    if order_total > Decimal("0.00") and already_debited + total_debit > order_total:
        raise ValidationError(
            f"Total debited ({already_debited + total_debit}) exceeds order amount ({order_total})."
        )


@transaction.atomic
def create_debit_note(
    *,
    owner,
    party,
    order: Optional[Order] = None,
    amount,
    tax_amount=Decimal("0.00"),
    reason: str = "",
    number: Optional[str] = None,
) -> DebitNote:
    dec_amount = _to_decimal(amount)
    dec_tax = _to_decimal(tax_amount)
    validate_debit_note_against_order(
        owner=owner,
        party=party,
        order=order,
        amount=dec_amount,
        tax_amount=dec_tax,
    )
    dn_number = (number or "").strip() or generate_debit_note_number(owner)
    if DebitNote.objects.filter(owner=owner, number=dn_number).exists():
        raise ValidationError(f"Debit Note number '{dn_number}' already exists.")

    return DebitNote.objects.create(
        owner=owner,
        party=party,
        order=order,
        number=dn_number,
        amount=dec_amount,
        tax_amount=dec_tax,
        reason=(reason or "").strip()[:255],
        status="draft",
    )


@transaction.atomic
def submit_debit_note(debit_note: DebitNote, actor) -> DebitNote:
    if debit_note.owner_id != actor.id:
        raise ValidationError("You do not have permission to submit this Debit Note.")
    if debit_note.status != "draft":
        raise ValidationError(f"Only draft Debit Notes can be submitted (current: {debit_note.status}).")
    debit_note.status = "submitted"
    debit_note.save(update_fields=["status"])
    return debit_note


@transaction.atomic
def approve_debit_note(debit_note: DebitNote, actor) -> tuple[DebitNote, LedgerTransaction]:
    if debit_note.owner_id != actor.id:
        raise ValidationError("You do not have permission to approve this Debit Note.")
    if debit_note.status not in ("draft", "submitted"):
        raise ValidationError(f"Cannot approve Debit Note in '{debit_note.status}' status.")

    validate_debit_note_against_order(
        owner=debit_note.owner,
        party=debit_note.party,
        order=debit_note.order,
        amount=debit_note.amount,
        tax_amount=debit_note.tax_amount,
        exclude_note_id=debit_note.id,
    )

    debit_note.status = "approved"
    debit_note.save(update_fields=["status"])

    gl_txn = post_debit_note_to_ledger(debit_note)
    return debit_note, gl_txn


@transaction.atomic
def post_debit_note_to_ledger(debit_note: DebitNote) -> LedgerTransaction:
    """
    Supplier Debit Note: reduces Accounts Payable (Debit) and Purchase Expense / Input Tax (Credit).
    Idempotent via uniq_gl_txn_owner_source. Financial-only: does NOT modify Stock or StockLedger.
    """
    existing = LedgerTransaction.objects.filter(
        owner=debit_note.owner,
        voucher_type=LedgerTransaction.VoucherType.DEBIT_NOTE,
        reference_type="DebitNote",
        reference_id=debit_note.id,
    ).first()
    if existing:
        return existing

    net_total = debit_note.amount + debit_note.tax_amount
    ap_acc = _get_or_create_account(
        debit_note.owner,
        "Accounts Payable",
        LedgerAccount.AccountType.LIABILITY,
        "2100",
    )
    purchase_return_acc = _get_or_create_account(
        debit_note.owner,
        "Purchase Returns & Allowances",
        LedgerAccount.AccountType.EXPENSE,
        "5100",
    )

    gl_txn = LedgerTransaction.objects.create(
        owner=debit_note.owner,
        voucher_type=LedgerTransaction.VoucherType.DEBIT_NOTE,
        date=timezone.now().date(),
        reference_type="DebitNote",
        reference_id=debit_note.id,
        reference_no=debit_note.number,
        narration=f"Debit Note {debit_note.number} for {debit_note.party.name}: {debit_note.reason}".strip(),
        total_debit=net_total,
        total_credit=net_total,
    )

    LedgerEntry.objects.create(
        transaction=gl_txn,
        account=ap_acc,
        party=debit_note.party,
        line_no=1,
        description=f"Debit Note {debit_note.number} - {debit_note.party.name}",
        debit=net_total,
        credit=Decimal("0.00"),
    )

    LedgerEntry.objects.create(
        transaction=gl_txn,
        account=purchase_return_acc,
        party=None,
        line_no=2,
        description=f"Debit Note {debit_note.number} (Base)",
        debit=Decimal("0.00"),
        credit=debit_note.amount,
    )

    if debit_note.tax_amount > Decimal("0.00"):
        tax_acc = _get_or_create_account(
            debit_note.owner,
            "Input Tax Credit Reversal",
            LedgerAccount.AccountType.ASSET,
            "1400",
        )
        LedgerEntry.objects.create(
            transaction=gl_txn,
            account=tax_acc,
            party=None,
            line_no=3,
            description=f"Debit Note {debit_note.number} (Tax)",
            debit=Decimal("0.00"),
            credit=debit_note.tax_amount,
        )

    return gl_txn


@transaction.atomic
def reject_debit_note(debit_note: DebitNote, actor, reason: str = "") -> DebitNote:
    if debit_note.owner_id != actor.id:
        raise ValidationError("You do not have permission to reject this Debit Note.")
    if debit_note.status not in ("draft", "submitted"):
        raise ValidationError(f"Cannot reject Debit Note in '{debit_note.status}' status.")
    debit_note.status = "rejected"
    if reason:
        debit_note.reason = f"{debit_note.reason} [Rejected: {reason}]".strip()[:255]
    debit_note.save(update_fields=["status", "reason"])
    return debit_note


@transaction.atomic
def cancel_debit_note(debit_note: DebitNote, actor, reason: str = "") -> DebitNote:
    if debit_note.owner_id != actor.id:
        raise ValidationError("You do not have permission to cancel this Debit Note.")
    if debit_note.status == "cancelled":
        raise ValidationError("Debit Note is already cancelled.")

    was_approved = debit_note.status == "approved"
    debit_note.status = "cancelled"
    if reason:
        debit_note.reason = f"{debit_note.reason} [Cancelled: {reason}]".strip()[:255]
    debit_note.save(update_fields=["status", "reason"])

    if was_approved:
        reverse_debit_note_ledger(debit_note, reason=reason)
    return debit_note


@transaction.atomic
def reverse_debit_note_ledger(debit_note: DebitNote, reason: str = "") -> Optional[LedgerTransaction]:
    original = LedgerTransaction.objects.filter(
        owner=debit_note.owner,
        voucher_type=LedgerTransaction.VoucherType.DEBIT_NOTE,
        reference_type="DebitNote",
        reference_id=debit_note.id,
    ).first()
    if not original:
        return None

    existing_rev = LedgerTransaction.objects.filter(
        owner=debit_note.owner,
        voucher_type=LedgerTransaction.VoucherType.JOURNAL,
        reference_type="DebitNoteReversal",
        reference_id=debit_note.id,
    ).first()
    if existing_rev:
        return existing_rev

    rev_txn = LedgerTransaction.objects.create(
        owner=debit_note.owner,
        voucher_type=LedgerTransaction.VoucherType.JOURNAL,
        date=timezone.now().date(),
        reference_type="DebitNoteReversal",
        reference_id=debit_note.id,
        reference_no=f"REV-{debit_note.number}",
        narration=f"Reversal of Debit Note {debit_note.number}: {reason}".strip(),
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
