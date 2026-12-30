# Phase 2.4-R — Migration Consistency

Scope: read-only SQLite URI connection (`mode=ro`), Django planning/check commands only. No `migrate` command that could apply operations was run.

## Active database evidence

Database: `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\db.sqlite3`.

- SHA-256 before read-only inspection: `68de85cf6a5c5f03916ba014555f6b31693d791aaeafdfb33f3a5db6b96ef007`.
- SHA-256 after the inspection/report write: `bdb981c14401be15c9ac0595ea17a01136de80314a5073b86f77b56eaa32c183`.
- The hashes differ. This task made no database write, migration, or schema command; therefore an external process modified the live database during the audit. The schema snapshot below is accurate only for the time of its read.
- `PRAGMA integrity_check`: `ok`.
- Direct read-only query of `django_migrations` returned:

| App | Migration | Recorded applied time |
|---|---|---|
| `financial_operations` | `0001_initial` | `2026-11-30 09:34:42.700040` |
| `rcs_messaging` | `0001_initial` | `2026-11-30 09:34:52.300897` |

The timestamps are UTC-style Django SQLite values (approximately 15:04 IST). This task did not run a schema-changing command, so the migrations were applied by another process before this inspection.

## Dependency and schema reconciliation

`financial_operations.0001_initial` depends on `platform_identity.0001_initial`, `payments.0004_payment_gateway_provider_registry`, `wallet.0002_walletrechargeorder_walletsettings_and_more`, and swappable `AUTH_USER_MODEL`. It contains five additive `CreateModel` operations, two indexes, two operation-level constraints, and unique event/attempt constraints.

`rcs_messaging.0001_initial` depends on `platform_identity.0001_initial` and swappable `AUTH_USER_MODEL`. It contains eight additive models, the brand provider-account field addition, and seven tenant/provider/idempotency uniqueness constraints.

All dependencies shown in `showmigrations --plan` were applied. `migrate --plan` reported no remaining operations.

## Physical schema result

The migration recorder matches the physical tables.

- Financial tables present: `financial_operations_financialoperation`, `financial_operations_financialoperationevent`, `financial_operations_financialoutboxevent`, `financial_operations_ledgerpostinglink`, and `financial_operations_providerattempt`.
- RCS tables present: `rcs_messaging_rcsprovideraccount`, `rcs_messaging_rcsbrand`, `rcs_messaging_rcsagent`, `rcs_messaging_rcsconsent`, `rcs_messaging_rcsconversation`, `rcs_messaging_rcsmessage`, `rcs_messaging_rcswebhookreceipt`, and `rcs_messaging_rcsusagerecord`.
- `PRAGMA table_info`, `index_list`, and `foreign_key_list` showed the expected tenant, user, wallet/payment, brand/agent, message, provider, and idempotency relationships. In particular, financial operations retain links to `wallet_walletrechargeorder`, `wallet_wallettransaction`, and `payments_paymenttransaction`; RCS tables retain separate provider, consent, usage, and webhook records.

## Assessment

There is no recorder/schema split and no pending migration drift. The unexpected state change is real: both migrations and their tables exist in the active database. Read-only evidence cannot identify the responsible process because command line/parent-process access was denied. No rollback, fake migration, or repair is justified.

Decision: Financial **PASS for migration consistency**; RCS **PASS for migration consistency**. Operational provenance remains conditional and is tracked in the lock report.
