# Phase 2.5 — Isolated Test Bootstrap Diagnostic

## Command under observation

```powershell
$env:BILLENTRA_TEST_RUN_ID='smsrcs-ui-20261130-1705'
.\.venv\Scripts\python.exe manage.py test sms_center.tests rcs_messaging.tests --settings=khatapro.test_settings --verbosity 2
```

No `--keepdb` flag was used. `khatapro/test_settings.py` derives the disposable database as `%TEMP%\billentra-isolated-tests\django-test-smsrcs-ui-20261130-1705.sqlite3`; it fail-closes if that path resolves to the live DB.

The runner explicitly printed `Destroying old test database` followed by `Creating test database`, so it did not reuse stale schema state. No active root `db.sqlite3` command was issued.

## Progress evidence

- The test DB was queried through SQLite `mode=ro` only.
- At first check: 278 migration rows; latest `scanner_config.0001_initial` at `2026-11-30 11:52:17 UTC`.
- Later check: 296 migration rows; latest `sms_center.0001_initial` at `2026-11-30 11:54:38 UTC`.
- Most recent check: 306 migration rows; latest `system_mode.0001_initial` at `2026-11-30 11:56:18 UTC`.
- Scanner migration source contains only `CreateModel` operations; no data migration, external call, or `RunPython` was found.
- The test’s system Python process was consuming CPU (632.9 CPU seconds at last observation), while its venv launcher remained present. This is evidence of active work, not a simple idle SQLite lock.

## Diagnosis

The full-project test bootstrap is unusually slow because Django must apply the repository-wide migration graph before focused labels run. It was still progressing, so no safe recovery action is justified. Process command line/parent inspection remains denied by Windows, and no process was killed. The unique disposable DB is retained untouched.

Result: **BLOCKED for final test result**, not failed. Re-check final test output only after the existing runner naturally exits. If it stops progressing for an operator-approved threshold, collect privileged process-stack evidence before any cleanup; do not delete the test file blindly.

## Post-completion attempt

A later fresh SMS-only run did reach execution: 4 tests ran in 16.564 seconds and exited 1 with 3 failures. Each affected normal-user assertion received HTTP 302. Investigation traced it to the existing inactive-user OTP firewall, not an Admin route: the test fixture had not set `is_active=True`. The fixture was corrected and another fresh run began with a distinct run ID. It is still in full-project migration bootstrap at the latest observation (279 migrations, latest `selfcheckout.0001_initial`), so no revised test outcome is yet available.
