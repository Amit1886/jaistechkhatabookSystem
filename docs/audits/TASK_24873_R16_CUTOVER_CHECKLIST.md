# TASK 24873-R16 — Production Cutover Checklist

1. **Maintenance Window**: Announce maintenance window and stop application workers.
2. **Database Backup**: Use `sqlite3.Connection.backup()` (or `pg_dump` if PostgreSQL) to a timestamped archive outside the app directory; verify `PRAGMA integrity_check;`.
3. **Media Backup**: Archive `media/` directory.
4. **Migration**: Run `python manage.py migrate commerce 0035_financial_document_models` and `python manage.py check`.
5. **Smoke Tests**: Verify Credit Note, Debit Note, Sales Return, and Purchase Return list/detail/print endpoints.
6. **Rollback**: Stop workers, restore pre-cutover DB + `media/` snapshot, checkout previous release tag, restart workers.
- Status: **READY**.
