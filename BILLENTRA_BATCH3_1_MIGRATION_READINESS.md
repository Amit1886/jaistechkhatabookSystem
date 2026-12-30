# Batch 3.1 — Migration Readiness

## Migration inspected

`rcs_messaging.0002_messaging_governance` depends on `rcs_messaging.0001_initial`, `platform_identity.0001_initial`, and the swappable auth model. It is additive: it creates `MessagingTemplateVersion`, `MessagingTemplateReview`, and `MessagingCampaignDraft` only.

## Schema review

- Tenant ownership: all version/campaign records have non-null tenant FKs to existing `tenants`; reviews link through the tenant-owned version.
- Authorship/review ownership: creator/reviewer FKs target existing `accounts_user`; protected creator/version relationships prevent unsafe deletion.
- Referential safety: campaign draft protects its version; review cascades only when its version is removed.
- Unique boundaries: version `(tenant, source_system, source_reference, channel, version_number)` and campaign `(tenant, idempotency_key)` constraints prevent duplicates across the intended scopes.
- Query indexes: tenant/channel/status/timestamp indexes exist for version/campaign lists.
- No existing tables/columns are altered, renamed, or deleted. Existing RCS/SMS/WhatsApp/cash-wallet records are unaffected.
- Model-level approved-snapshot immutability is enforced by the application model/service. It cannot be expressed as a portable SQLite check constraint because it depends on prior state; application authorization and audit history are the enforcement boundary.

## Non-mutating evidence

```powershell
python manage.py sqlmigrate rcs_messaging 0002 --settings=khatapro.test_settings
python manage.py makemigrations rcs_messaging --check --dry-run --settings=khatapro.test_settings
```

`sqlmigrate` exited 0 and showed only new governance tables, FK indexes, constraints, and SQLite temporary-table rebuilds required when adding unique constraints to newly created tables. `makemigrations --check --dry-run` exited 0: `No changes detected in app 'rcs_messaging'`.

Reverse behavior is Django's normal reverse `DeleteModel` path: it removes only these new tables (and their dependent review/campaign data), never pre-existing RCS tables. No active database migration or reverse was executed.

Decision: **READY FOR EXPLICIT MIGRATION APPROVAL**, not applied.
