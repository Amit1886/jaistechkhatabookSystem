# TASK 24873-R9 — Credit Note Security & Tenant Isolation

## 1. Tenant Scoping
- All list, create, detail, action, print, and API views filter `CreditNote`, `Party`, and `Invoice` by `owner=request.user`.
- Cross-tenant requests to `credit_note_detail`, `credit_note_print`, `credit_note_action`, and `credit_note_api_detail` return HTTP `404`.
- `credit_note_action` enforces `POST`-only (`405` on GET).
