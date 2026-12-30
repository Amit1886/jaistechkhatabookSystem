# TASK 24873-R14 — Performance Audit

- List views use `select_related("party", ...)` and bounded slicing (`[:200]`).
- Detail views use `prefetch_related("entries", "entries__account", "entries__party")` for `LedgerTransaction`.
- Status: **PASS**.
