# Batch 3.5 Database Integrity Report

**Final status: NOT RUN (correctly blocked by active lock).**

## Active database observed metadata

| Field | Value |
| --- | --- |
| Path | `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\db.sqlite3` |
| Size | 25,706,496 bytes |
| Last write | 2026-11-30 17:48:33 local time |
| WAL / SHM / journal | Not present at inspection time |

## Why verification did not run

Windows Restart Manager directly confirmed an existing handle on `db.sqlite3` held by PID 17616. Batch instructions require stopping if any lock remains. Therefore:

- SHA-256: **NOT RUN**
- Read-only `PRAGMA integrity_check`: **NOT RUN**
- Database open through SQLite/Django: **NOT RUN**
- Migration or write query: **NOT RUN**

No claim about database integrity is made. The next permitted action is only after Restart Manager reports no affected processes: read the file hash, open SQLite with a read-only connection, run `PRAGMA integrity_check`, and record WAL/SHM state without changing it.
