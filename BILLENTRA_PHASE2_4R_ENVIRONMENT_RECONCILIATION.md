# Phase 2.4-R — Environment Reconciliation

Date: 30 November 2026 (IST). Scope: read-only inspection; no migration, application-code, schema, or active-database write was performed.

## Identity and safety baseline

- Repository root: `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`.
- Git branch, HEAD, and working-tree status: **unavailable**. Git rejected all read commands because the repository owner SID differs from the sandbox SID (`dubious ownership`). The setting was not bypassed and no Git configuration was changed.
- No `DATABASE_URL`, `SQLITE_PATH`, `KP_APP_DATA_DIR`, or `DJANGO_SETTINGS_MODULE` override was visible in the invoking shell. `DEBUG=release` was present.
- `manage.py` selects `khatapro.settings` for normal commands and `khatapro.test_settings` when `test` occurs in argv. On Windows it defaults `KP_APP_DATA_DIR` to `_appdata\Billentra`, but also defaults `DESKTOP_MODE=0`; with `DESKTOP_MODE=0`, `khatapro/settings.py` resolves the normal database to the repository-root `db.sqlite3` when it exists.
- Actual normal-settings SQLite path established from the settings logic and path presence: `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\db.sqlite3` (25,706,496 bytes at inspection). `_appdata\Billentra\db.sqlite3` also exists (20,914,176 bytes) but is not selected under these observed normal-mode conditions.

## Process and server observation

- No listener was found on ports 8080, 8000, or 3100; no local Django server was therefore running.
- Two Python processes were observed, both started 30 November 2026 15:06:31 IST: project `.venv\Scripts\python.exe` PID 24272 and system Python 3.11 PID 27788. The latter had substantial CPU/handle use. Process command lines and parentage could not be queried because Windows denied CIM process access.
- These are candidates for the file lock; ownership cannot be proven without privileged process-handle inspection. Neither process was stopped or altered.

## Test isolation configuration

`khatapro/test_settings.py` places its base and Django-created test databases in `%TEMP%\billentra-isolated-tests` with a `BILLENTRA_TEST_RUN_ID`/PID suffix. It compares the resolved test path with the normal configured database and exits fail-closed on equality. This is an appropriate isolation guard, provided each test run uses a new run ID and no `--keepdb` stale file is reused.

## Non-mutating Django evidence

Commands were run with an ephemeral inspection-only `DJANGO_SECRET_KEY` and `DEBUG=True`; no configuration file was changed.

```powershell
.\.venv\Scripts\python.exe manage.py showmigrations financial_operations rcs_messaging --plan
.\.venv\Scripts\python.exe manage.py migrate --plan
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py check
```

Results:

- Both `financial_operations.0001_initial` and `rcs_messaging.0001_initial` show `[X]`.
- `migrate --plan`: `Planned operations: No planned migration operations.`
- `makemigrations --check --dry-run`: `No changes detected`, exit 0.
- `check`: `System check identified no issues (0 silenced)`, exit 0.

## Conclusion

The active normal database is internally consistent with the two new initial migrations. The earlier “pending migration” observation is stale relative to the database state now observed. The applying process cannot be attributed conclusively from read-only evidence. A second SHA-256 after inspection differed (recorded in the lock report), proving concurrent external activity while this audit was running. Financial: **CONDITIONAL**; RCS: **CONDITIONAL**—schema consistency passes, but active-process ownership and change provenance remain unresolved.
