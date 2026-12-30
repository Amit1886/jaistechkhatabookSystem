# TASK 24873-R15 — Production Pre-Cutover Backup Checklist

1. **Database Backup**: Use `sqlite3.Connection.backup()` (or `pg_dump` if PostgreSQL) to a timestamped archive outside the app directory.
2. **Media Backup**: Archive `media/` directory.
3. **Config Backup**: Archive `.env` / settings metadata securely (no secrets in logs).
4. **Integrity Check**: Run `PRAGMA integrity_check;` on the backup before cutover.
5. **Rollback**: Stop app, restore pre-cutover DB + `media/` snapshot, checkout previous release tag, restart app.
- Status: **READY**.
