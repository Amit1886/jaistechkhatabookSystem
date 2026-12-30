# TASK 24873-R9 — Credit Note Accounting Integration

## 1. Authoritative Ledger
- Uses `ledger.models.LedgerTransaction` (`VoucherType.CREDIT_NOTE = "credit_note"`) and `ledger.models.LedgerEntry`.
- Atomic `@transaction.atomic` posting on approval.
- Idempotent via `uniq_gl_txn_owner_source` check on `(owner, CREDIT_NOTE, "CreditNote", credit_note.id)`.

## 2. Balanced Double-Entry
- Debit: `Sales Returns & Allowances` (`amount`)
- Debit (if `tax_amount > 0`): `Output Tax Payable` (`tax_amount`)
- Credit: `Accounts Receivable` with `party=credit_note.party` (`amount + tax_amount`)
- `total_debit == total_credit == amount + tax_amount`.

## 3. Reversal
- Cancelling an `approved` Credit Note creates an auditable `LedgerTransaction` (`VoucherType.JOURNAL`, `reference_type="CreditNoteReversal"`, `reference_id=credit_note.id`) swapping debits and credits without deleting `LedgerEntry` rows.
