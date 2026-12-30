# TASK 24873-R10 — Debit Note Security & Tenant Isolation

## 1. Tenant Scoping
- All list, create, detail, action, print, and API views filter `DebitNote`, `Party`, and `Order` by `owner=request.user`.
- Cross-tenant requests to `debit_note_detail`, `debit_note_print`, `debit_note_action`, and `debit_note_api_detail` return HTTP `404`.
- `debit_note_action` enforces `POST`-only (`405` on GET).
