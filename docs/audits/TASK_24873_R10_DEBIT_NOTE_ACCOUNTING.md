# TASK 24873-R10 — Debit Note Accounting Integration

## 1. Authoritative Ledger
- Uses `ledger.models.LedgerTransaction` (`VoucherType.DEBIT_NOTE = "debit_note"`) and `ledger.models.LedgerEntry`.
- Atomic `@transaction.atomic` posting on approval, idempotent via `uniq_gl_txn_owner_source`.

## 2. Balanced Double-Entry (Supplier Debit Note)
- Debit: `Accounts Payable` with `party=debit_note.party` (`amount + tax_amount`)
- Credit: `Purchase Returns & Allowances` (`amount`)
- Credit (if `tax_amount > 0`): `Input Tax Credit Reversal` (`tax_amount`)
- `total_debit == total_credit == amount + tax_amount`.

## 3. Reversal
- Cancelling an `approved` Debit Note creates an auditable `LedgerTransaction` (`VoucherType.JOURNAL`, `reference_type="DebitNoteReversal"`, `reference_id=debit_note.id`) without deleting `LedgerEntry` rows.
