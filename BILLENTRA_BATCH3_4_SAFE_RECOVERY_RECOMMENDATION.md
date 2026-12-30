# Batch 3.4 Safe Recovery Recommendation

**Final status: BLOCKED for migration/testing; no destructive recovery action is authorized.**

## Current situation: OWNED BUT IDLE

PID 17616 (`Python 3.11`) has direct Restart Manager handle evidence for the active project `db.sqlite3`. A short sample shows no CPU or handle-count movement, but Windows denies access to its command line and parent. Idle does not establish that it is safe to terminate.

## Safest next action

1. Leave PID 17616 running; do not use Task Manager, `Stop-Process`, `taskkill`, or IDE process closure to force it down.
2. Ask the process/session owner to inspect the terminal that began at 17:36:24 and let the operation finish naturally. Capture the terminal command, final output, and exit code.
3. When it exits naturally, confirm with Restart Manager that the exact `db.sqlite3` path has no affected applications.
4. Only then, read the database SHA-256 and run a read-only SQLite integrity check.
5. After those safety checks, configure a **new uniquely named disposable test database** and run the Batch 3.3 migration/test sequence there. Never run it against the active `db.sqlite3`.

## Classification-to-action matrix

| Observed condition | Safe action |
| --- | --- |
| OWNED AND ACTIVE | Wait for natural completion; capture final terminal result. |
| OWNED BUT IDLE (current) | Obtain process-owner confirmation; do not infer safety from inactivity. |
| OWNERSHIP UNKNOWN | Use read-only Restart Manager/approved diagnostics; do not run competing work. |
| ACCESS DENIED | Record the error and ask the authorized desktop owner to inspect it. |
| LOCK NO LONGER PRESENT | Hash + read-only integrity check, then one isolated disposable DB run. |

## Prohibited actions retained

No process termination, lock-file deletion, SQLite WAL/SHM/journal manipulation, database copy/rename/replace, active-database migration, provider call, wallet/credit debit, or dispatch is recommended or was performed.
