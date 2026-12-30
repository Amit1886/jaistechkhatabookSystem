# TASK 24873-R13 — Security Audit

- All list, create, detail, action, print, and API views filter by `owner=request.user`.
- State-changing action endpoints enforce `POST`-only (`405` on GET).
- Cross-tenant requests are denied (`302`/`404`).
- Status: **PASS**.
