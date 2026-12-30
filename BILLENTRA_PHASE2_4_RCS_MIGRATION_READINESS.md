# Billentra Phase 2.4 — RCS Migration Readiness

Date: 2026-11-30 (Asia/Kolkata)  
Status: **REVIEW REQUIRED**

## Current observed state

`manage.py showmigrations` now reports:

```text
financial_operations  [X] 0001_initial
rcs_messaging          [X] 0001_initial
payments               [X] 0001_initial ... 0004_payment_gateway_provider_registry
wallet                 [X] 0001_initial, 0002_walletrechargeorder_walletsettings_and_more
sms_center             [X] 0001_initial ... 0003_smslog_wallet_transaction
```

This differs from prior Phase 2.3 reports, which recorded the two Phase 2 migrations as pending. This task did **not** run `migrate` against the active DB. Treat the migration state as an external state change that requires review before further schema work.

## Expected schema

`financial_operations.0001_initial` is additive (operations/events/attempts/outbox/link tables). `rcs_messaging.0001_initial` is additive (provider accounts, brands, agents, consent, conversations, messages, webhook receipts and usage records). Neither migration alters or deletes historical wallet, payment, SMS, or WhatsApp tables.

## Safety evidence / limitation

- Active database file: `db.sqlite3`.
- A SHA-256 read was blocked because another local process has an active file lock.
- A direct SQLite inspection command was not completed due a shell quoting error; no database mutation was attempted.
- Fresh disposable tests previously applied both migrations successfully.

## Backup and rollback plan

1. Stop/identify the process holding the DB only with the operator's approval.
2. Verify `PRAGMA integrity_check`, calculate SHA-256 and copy the closed DB to a timestamped backup location.
3. Record `showmigrations`, table list and row counts for the new tables.
4. Do not reverse migrations on a shared/development DB without a restore-tested rollback plan. These additions reference tenant/user/payment/wallet records; rollback needs a separate approved maintenance window.

## Command that would apply migrations (DO NOT RUN without approval)

```powershell
$env:DJANGO_SECRET_KEY='<approved-secret>'; $env:DEBUG='True'; .\.venv\Scripts\python.exe manage.py migrate rcs_messaging financial_operations --noinput
```

No active migration is being requested or applied by this report.
