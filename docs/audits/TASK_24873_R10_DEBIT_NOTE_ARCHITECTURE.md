# TASK 24873-R10 — Debit Note Architecture & Business Direction

## 1. Business Direction Decision
- `commerce.models.DebitNote` links to `party` (`khataapp.Party`) and `order` (`commerce.Order`, purchase/supplier side), whereas `CreditNote` links to `invoice` (`commerce.Invoice`, sales/customer side).
- Therefore, `DebitNote` is implemented as a **Supplier Debit Note** (reducing supplier payable / claiming an amount back from a supplier).

## 2. Service Layer
- `commerce/services/debit_notes.py`: `generate_debit_note_number`, `validate_debit_note_against_order`, `create_debit_note`, `submit_debit_note`, `approve_debit_note`, `post_debit_note_to_ledger`, `reject_debit_note`, `cancel_debit_note`, `reverse_debit_note_ledger`.
- Strict `Decimal` arithmetic (`ROUND_HALF_UP`, 2 decimal places).
