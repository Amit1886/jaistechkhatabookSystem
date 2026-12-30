# TASK 24873-R12 — Purchase Return Security & Tenant Isolation

- All views, APIs, and print endpoints scope `PurchaseReturn`, `Party`, `Product`, and `Order` by `owner=request.user`.
- Cross-tenant requests are denied (`302`/`404`).
