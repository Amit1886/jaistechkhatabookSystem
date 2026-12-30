# TASK 24873-R10 — Debit Note Backend & API

## 1. Views & Routes (`commerce/urls.py`, `commerce/views.py`)
- `commerce:debit_note_list` (`/commerce/debit-notes/`)
- `commerce:debit_note_create` (`/commerce/debit-notes/create/`)
- `commerce:debit_note_detail` (`/commerce/debit-notes/<int:note_id>/`)
- `commerce:debit_note_action` (`/commerce/debit-notes/<int:note_id>/action/<str:action>/`, POST-only)
- `commerce:debit_note_print` (`/commerce/debit-notes/<int:note_id>/print/`)

## 2. JSON APIs
- `commerce:debit_note_api_list` (`/commerce/api/debit-notes/` — GET list, POST create)
- `commerce:debit_note_api_detail` (`/commerce/api/debit-notes/<int:note_id>/` — GET detail)
