# TASK 24873-R11 — Sales Return Security & Tenant Isolation

- All views, APIs, and print endpoints scope `SalesReturn`, `Party`, `Product`, `Invoice`, and `Warehouse` by `owner=request.user`.
- Cross-tenant requests return HTTP `404`.
