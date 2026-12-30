"""
Step 63 & Step 73.8 & Step 73.20: Full-Stack Bank Reconciliation Statement (BRS) Engine.
Computes mathematically verified, standard accounting reconciliation between:
- Bank Statement Closing Balance (from bank/institution)
- Cash Book Closing Balance (from dedicated or shared General Ledger Bank Account)
- Raw Variance vs Adjusted Variance
- Unmatched / Direct Credits (+ to Cash Book)
- Unmatched / Direct Debits (- from Cash Book)
- Prior Period Timing / Opening Balance Variance
- Controlled Opening Balance Evidence Status
"""
from decimal import Decimal
from typing import Dict, Any, Optional
from datetime import date
from django.utils import timezone
from django.db.models import Sum, Q

from ledger.models import LedgerAccount, LedgerEntry
from bank_import.models import BankAccount, BankTransaction


def compute_comprehensive_brs(user, bank_account_id: int, as_of_date: Optional[date] = None) -> Dict[str, Any]:
    """
    Computes mathematically rigorous BRS with full audit trail and explanation of discrepancies.
    Separates dedicated GL subaccount balance from shared fallback balance.
    Clearly reports:
    - statement_closing_balance
    - cash_book_balance
    - matched_transaction_total
    - unmatched_credits (direct deposits)
    - unmatched_debits (direct debits)
    - raw_variance (Statement Closing - Cash Book Balance)
    - adjusted_variance (Statement Closing - Adjusted Cash Book Balance)
    - approved_adjustments
    - pending_opening_evidence
    """
    if not as_of_date:
        as_of_date = timezone.now().date()

    bank_acc = BankAccount.objects.select_related("connection", "connection__bank", "ledger_account").get(
        id=bank_account_id,
        connection__owner=user
    )

    # 1. Bank Statement Closing Balance
    bank_statement_balance = bank_acc.current_balance

    # 2. General Ledger / Cash Book Balance
    ledger_acc = bank_acc.ledger_account
    is_dedicated_mapping = (ledger_acc is not None)
    if not ledger_acc:
        ledger_acc = LedgerAccount.objects.filter(owner=user, code="BANK").first()

    cash_book_balance = Decimal("0.00")
    posted_entry_ids = set()
    posted_references = set()
    if ledger_acc:
        entries = LedgerEntry.objects.filter(account=ledger_acc, transaction__date__lte=as_of_date).select_related("transaction")
        total_dr = entries.aggregate(Sum("debit"))["debit__sum"] or Decimal("0.00")
        total_cr = entries.aggregate(Sum("credit"))["credit__sum"] or Decimal("0.00")
        cash_book_balance = total_dr - total_cr
        for e in entries:
            posted_entry_ids.add(e.id)
            if e.transaction.reference_no:
                posted_references.add(e.transaction.reference_no.strip().lower())
            if e.description:
                posted_references.add(e.description.strip().lower())

    # 3. Matched transactions total for this specific bank account
    matched_txns = BankTransaction.objects.filter(
        account=bank_acc,
        transaction_date__lte=as_of_date,
        reconciliation_status=BankTransaction.ReconciliationStatus.MATCHED
    )
    matched_transaction_total = sum((t.amount for t in matched_txns), Decimal("0.00"))

    # 4. Unmatched / Direct Bank Transactions
    all_unrec_credits = BankTransaction.objects.filter(
        account=bank_acc,
        transaction_date__lte=as_of_date,
        transaction_type=BankTransaction.TxnType.CREDIT,
        reconciliation_status__in=[BankTransaction.ReconciliationStatus.UNRECONCILED, BankTransaction.ReconciliationStatus.UNDER_REVIEW],
    )
    all_unrec_debits = BankTransaction.objects.filter(
        account=bank_acc,
        transaction_date__lte=as_of_date,
        transaction_type=BankTransaction.TxnType.DEBIT,
        reconciliation_status__in=[BankTransaction.ReconciliationStatus.UNRECONCILED, BankTransaction.ReconciliationStatus.UNDER_REVIEW],
    )

    # Exclude any transaction whose reference/description is already posted in Cash Book
    genuine_direct_credits = []
    for t in all_unrec_credits:
        if t.matched_ledger_entry_id or t.raw_payload.get("is_archived") or t.raw_payload.get("is_excluded"):
            continue
        ref_clean = (t.reference_number or "").strip().lower()
        desc_clean = (t.description or "").strip().lower()
        if ref_clean and ref_clean in posted_references:
            continue
        if desc_clean and any(desc_clean in p_ref for p_ref in posted_references):
            continue
        genuine_direct_credits.append(t)

    genuine_direct_debits = []
    for t in all_unrec_debits:
        if t.matched_ledger_entry_id or t.raw_payload.get("is_archived") or t.raw_payload.get("is_excluded"):
            continue
        ref_clean = (t.reference_number or "").strip().lower()
        desc_clean = (t.description or "").strip().lower()
        if ref_clean and ref_clean in posted_references:
            continue
        if desc_clean and any(desc_clean in p_ref for p_ref in posted_references):
            continue
        genuine_direct_debits.append(t)

    unmatched_credits_total = sum((t.amount for t in genuine_direct_credits), Decimal("0.00"))
    unmatched_debits_total = sum((t.amount for t in genuine_direct_debits), Decimal("0.00"))

    # 5. Raw Variance = Statement Closing - Cash Book Balance
    raw_variance = bank_statement_balance - cash_book_balance

    # 6. Adjusted Cash Book Balance = Cash Book + Unmatched Credits - Unmatched Debits
    adjusted_cash_book = cash_book_balance + unmatched_credits_total - unmatched_debits_total

    # 7. Adjusted Variance = Statement Closing - Adjusted Cash Book Balance
    adjusted_variance = bank_statement_balance - adjusted_cash_book

    # 8. Opening balance & documentary evidence status
    has_approved_opening = bank_acc.opening_balance_records.filter(status="approved").exists()
    pending_opening_evidence = not has_approved_opening
    statement_source_type = "VERIFIED_LIVE" if bank_acc.connection.auth_credentials else "SANDBOX_MOCK"

    is_reconciled = (adjusted_variance == Decimal("0.00"))

    # Historical attribution status
    historical_attribution_pending = False
    if is_dedicated_mapping and cash_book_balance == Decimal("0.00") and matched_transaction_total > Decimal("0.00"):
        historical_attribution_pending = True

    if is_reconciled:
        status_verdict = "RECONCILED"
        explanation_note = "Reconciled with zero adjusted variance."
    elif historical_attribution_pending:
        status_verdict = "HISTORICAL ATTRIBUTION PENDING"
        explanation_note = (
            f"Dedicated GL mapping is active ({ledger_acc.code}), but historical entries remain on the legacy GL account. "
            f"Dedicated Cash Book Balance: ₹0.00 | Statement Closing: ₹{bank_statement_balance:,.2f}. "
            f"Matched transactions: ₹{matched_transaction_total:,.2f} pending historical reattribution."
        )
    elif pending_opening_evidence and adjusted_variance != Decimal("0.00"):
        status_verdict = "PROVISIONAL — EVIDENCE REQUIRED"
        mapping_warning = "" if is_dedicated_mapping else " (Caution: Cash-book balance is from shared business ledger, not an isolated dedicated GL subaccount)."
        explanation_note = (
            f"Provisional BRS Status: Opening balance verification pending{mapping_warning}. "
            f"Raw variance: ₹{raw_variance:,.2f} | Direct statement adjustments: +₹{unmatched_credits_total:,.2f} credits, -₹{unmatched_debits_total:,.2f} debits | "
            f"Adjusted variance: ₹{abs(adjusted_variance):,.2f}. "
            f"Official bank certificate upload required via Opening Balances Console."
        )
    else:
        status_verdict = "NOT_RECONCILED"
        explanation_note = (
            f"Adjusted variance of ₹{abs(adjusted_variance):,.2f} remains after statement adjustments "
            f"(Credits: +₹{unmatched_credits_total:,.2f}, Debits: -₹{unmatched_debits_total:,.2f})."
        )

    return {
        "as_of_date": str(as_of_date),
        "account_id": bank_acc.id,
        "account_name": f"{bank_acc.connection.bank.name} - {bank_acc.account_number_masked}",
        "bank_statement_balance": float(bank_statement_balance),
        "statement_opening_balance": float(bank_acc.opening_balance or Decimal("0.00")),
        "statement_source_type": statement_source_type,
        "cash_book_balance": float(cash_book_balance),
        "gl_opening_balance": 0.0,
        "is_dedicated_mapping": is_dedicated_mapping,
        "historical_attribution_pending": historical_attribution_pending,
        "gl_account_name": f"{ledger_acc.code} - {ledger_acc.name}" if ledger_acc else "None",
        "matched_transaction_total": float(matched_transaction_total),
        "unmatched_credits": float(unmatched_credits_total),
        "unmatched_credits_count": len(genuine_direct_credits),
        "unmatched_debits": float(unmatched_debits_total),
        "unmatched_debits_count": len(genuine_direct_debits),
        "pending_bank_charges": float(unmatched_debits_total),
        "raw_variance": float(raw_variance),
        "adjusted_cash_book": float(adjusted_cash_book),
        "adjusted_variance": float(adjusted_variance),
        "unexplained_difference": float(adjusted_variance),
        "is_reconciled": is_reconciled,
        "status_verdict": status_verdict,
        "has_approved_opening": has_approved_opening,
        "pending_opening_evidence": pending_opening_evidence,
        "explanation_note": explanation_note,
    }
