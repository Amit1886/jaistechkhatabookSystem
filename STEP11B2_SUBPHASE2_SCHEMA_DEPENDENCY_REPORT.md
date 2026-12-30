# PHASE 11B-2 SUBPHASE 2 — SCHEMA & POSTGRESQL DEPENDENCY REPORT

**Status:** ZERO-MIGRATION VERIFIED (`makemigrations --check --dry-run` → `No changes detected`)

## Zero-Migration Compliance
- No Django schema migrations were created or applied during Subphase 2.
- `python manage.py makemigrations --check --dry-run` exited with code 0 (`No changes detected`).

## Documented Phase 11B-5 / Production Dependencies
1. **PostgreSQL `select_for_update()` Row-Level Locking:**
   - All service methods (`accept_grn`, `approve_and_post_financials`, `approve_supplier_payment`, `reject_supplier_payment`, `mark_cheque_cleared`, `mark_cheque_bounced`) retain canonical `select_for_update()` calls for production PostgreSQL, paired with `sqlite_acquire_write_lock` for SQLite development/testing.
   - **Documented Exception:** Live PostgreSQL `select_for_update()` row-locking was **not executed** in this environment because no PostgreSQL test server is configured; all tests ran against the isolated SQLite test database.
2. **Database-Level Unique Constraints (Deferred to Phase 11B-5):**
   - Unique partial/composite constraints on `(reference_type, reference_id)` in `LedgerTransaction` and `StockLedger` and `idempotency_key` uniqueness where not yet enforced at the DB level remain documented for Phase 11B-5 schema hardening.
