# TASK 24873-R9 — Credit Note Architecture

## 1. Model & Migration
- Reuses `commerce.models.CreditNote` created in `commerce/migrations/0035_financial_document_models.py` (no migration edits).
- Fields: `owner`, `party`, `invoice`, `number`, `amount`, `tax_amount`, `reason`, `status`, `created_at`.

## 2. Service Layer
- `commerce/services/credit_notes.py`:
  - `generate_credit_note_number(owner)`
  - `validate_credit_note_against_invoice(...)`
  - `create_credit_note(...)`
  - `submit_credit_note(...)`
  - `approve_credit_note(...)`
  - `post_credit_note_to_ledger(...)`
  - `reject_credit_note(...)`
  - `cancel_credit_note(...)`
  - `reverse_credit_note_ledger(...)`

## 3. Financial Arithmetic
- Strict `Decimal` arithmetic (`ROUND_HALF_UP`, 2 decimal places); float inputs raise `ValidationError`.
