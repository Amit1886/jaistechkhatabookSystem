# TASK 24873-R9 — Credit Note Backend & API

## 1. Views & Routes (`commerce/urls.py`, `commerce/views.py`)
- `commerce:credit_note_list` (`/commerce/credit-notes/`)
- `commerce:credit_note_create` (`/commerce/credit-notes/create/`)
- `commerce:credit_note_detail` (`/commerce/credit-notes/<int:note_id>/`)
- `commerce:credit_note_action` (`/commerce/credit-notes/<int:note_id>/action/<str:action>/`, POST-only)
- `commerce:credit_note_print` (`/commerce/credit-notes/<int:note_id>/print/`)

## 2. JSON APIs
- `commerce:credit_note_api_list` (`/commerce/api/credit-notes/` — GET list, POST create)
- `commerce:credit_note_api_detail` (`/commerce/api/credit-notes/<int:note_id>/` — GET detail)

## 3. Validation
- Prevents excessive credits exceeding `invoice.amount`.
- Prevents crediting cancelled invoices or mismatched parties.
- Enforces unique tenant-scoped Credit Note numbers.
