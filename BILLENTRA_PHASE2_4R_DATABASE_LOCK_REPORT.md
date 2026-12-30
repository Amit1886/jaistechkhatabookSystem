# Phase 2.4-R — Database Lock Report

## Observation

The active root `db.sqlite3` was held by another process during early inspection. PowerShell `Get-FileHash` initially failed with a sharing-access error. A Python read-only SQLite URI connection subsequently succeeded, as did a read-only stream SHA-256 computation, so the lock is not a corruption signal by itself.

## Safe evidence

- Two Python processes were present: project-venv PID 24272 and system-Python PID 27788, both started at 15:06:31 IST on 30 November 2026.
- No listener was present on 8080/8000/3100.
- Windows denied read-only CIM access to command lines and parents, so no process can be identified as the actual SQLite holder.
- The active database remained readable through SQLite read-only mode and `PRAGMA integrity_check` returned `ok`.
- SHA-256 before/after this audit: `68de85cf6a5c5f03916ba014555f6b31693d791aaeafdfb33f3a5db6b96ef007` → `bdb981c14401be15c9ac0595ea17a01136de80314a5073b86f77b56eaa32c183`.
- The changed hash proves a concurrent external write. No write-capable command was run by this task, so this audit cannot establish a stable final snapshot or attribute the writer.

## Actions deliberately not taken

No process was terminated, suspended, or reconfigured. No SQLite lock/WAL file was removed. No database copy, backup, migration, or write query was made. No live server was started.

## Recommended operator follow-up

1. Identify the desktop/process owner outside this restricted session before starting another server or applying future migrations.
2. Gracefully close the owner application when approved, then take a verified backup and re-check the hash/integrity.
3. Keep all test runs on a unique `BILLENTRA_TEST_RUN_ID` under `%TEMP%\billentra-isolated-tests`; do not reuse a stale `--keepdb` database.

Decision: Financial **CONDITIONAL** and RCS **CONDITIONAL**. The database was internally consistent at the read point, but an active external writer and unresolved lock ownership prevent a stable acceptance decision.
