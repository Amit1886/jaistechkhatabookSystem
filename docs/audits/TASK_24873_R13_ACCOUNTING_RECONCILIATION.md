# TASK 24873-R13 — Accounting Reconciliation Audit

## 1. Authoritative Ledger (`ledger.models.LedgerTransaction` & `LedgerEntry`)
- **R9 Credit Note**: `VoucherType.CREDIT_NOTE`, `reference_type="CreditNote"`. Debit `Sales Returns & Allowances` (`amount`) + `Output Tax Payable` (`tax_amount`), Credit `Accounts Receivable` (`party`, `amount + tax_amount`). Reversal: `CreditNoteReversal` (`VoucherType.JOURNAL`).
- **R10 Debit Note**: `VoucherType.DEBIT_NOTE`, `reference_type="DebitNote"`. Debit `Accounts Payable` (`party`, `amount + tax_amount`), Credit `Purchase Returns & Allowances` (`amount`) + `Input Tax Credit Reversal` (`tax_amount`). Reversal: `DebitNoteReversal` (`VoucherType.JOURNAL`).
- **R11 Sales Return**: `VoucherType.CREDIT_NOTE`, `reference_type="SalesReturn"`. Debit `Sales Returns & Allowances`, Credit `Accounts Receivable` (`party`). Reversal: `SalesReturnReversal` (`VoucherType.JOURNAL`).
- **R12 Purchase Return**: `VoucherType.DEBIT_NOTE`, `reference_type="PurchaseReturn"`. Debit `Accounts Payable` (`party`), Credit `Purchase Returns & Allowances`. Reversal: `PurchaseReturnReversal` (`VoucherType.JOURNAL`).

## 2. Verification
- All four workflows enforce `total_debit == total_credit`, `@transaction.atomic`, DB-level idempotency (`uniq_gl_txn_owner_source`), and immutable `LedgerEntry` reversals.
- Status: **PASS**.
