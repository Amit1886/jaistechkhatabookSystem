# Batch 3.3 Isolated Migration Report

**Status: BLOCKED — not executed.**

## Why execution was not safe

An existing process has an exclusive lock on the active `db.sqlite3`, while the command line/working directory of the two candidate Python processes cannot be read. The task explicitly prohibits starting a duplicate bootstrap when an existing one may still be running. Consequently, no disposable database was created and no Django migration/check command was run in this batch.

This avoids any possibility of accidentally competing with the existing bootstrap or selecting the active database.

## Static migration review (not migration execution)

Target migration: `rcs_messaging/migrations/0002_messaging_governance.py`.

- Dependencies: `platform_identity.0001_initial`, `rcs_messaging.0001_initial`, and the swappable user model.
- Additive operations only: creates `MessagingTemplateVersion`, `MessagingTemplateReview`, and `MessagingCampaignDraft`.
- Tenant ownership: both primary records have non-null `tenant` foreign keys; the version and campaign creator are protected user foreign keys.
- Referential behavior: review rows cascade with their version; approved/campaign creator references are protected or set null exactly as declared by the migration.
- Constraints: `msg_tpl_version_once` (tenant/source/channel/version) and `msg_campaign_idempotency_once` (tenant/idempotency key).
- Indexes: `msg_tpl_tenant_state_idx` and `msg_campaign_tenant_state_idx`.

No assertion is made here about the actual isolated schema, foreign keys, indexes, migration-recorder record, reverse migration, Django checks, or drift checks because those commands were deliberately not run.

## Deferred isolated-only command sequence

After the unresolved process completes and a unique database path is confirmed disconnected from `db.sqlite3`, the required sequence is:

```powershell
python manage.py showmigrations rcs_messaging --settings=khatapro.test_settings
python manage.py migrate rcs_messaging 0002_messaging_governance --settings=khatapro.test_settings
python manage.py check --settings=khatapro.test_settings
python manage.py makemigrations --check --dry-run --settings=khatapro.test_settings
python manage.py sqlmigrate rcs_messaging 0002 --settings=khatapro.test_settings
```

The process must be configured to use a newly named disposable SQLite database before any command above is executed. The final test process's database path and connection must be captured as evidence.
