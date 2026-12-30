# Billentra Phase 2.2 — Financial Focused Test Results

Date: 2026-11-30 (Asia/Kolkata)  
Status: **BLOCKED**

## Command and isolated database

```text
DJANGO_SECRET_KEY=<ephemeral test-only value>
DEBUG=True
BILLENTRA_TEST_RUN_ID=phase21-fc71ed9c2fcc44e9892cfa4703915f0d
.venv\\Scripts\\python.exe manage.py test financial_operations rcs_messaging --settings=khatapro.test_settings --keepdb --verbosity 2
```

The fresh disposable DB was:

```text
%TEMP%\\billentra-isolated-tests\\django-test-phase21-fc71ed9c2fcc44e9892cfa4703915f0d.sqlite3
```

It is distinct from the active desktop database. No active DB migration was applied.

## Migration-harness result

The fresh schema completed both new migrations and the previously suspect distribution migration:

```text
Applying distribution.0001_initial... OK
Applying wallet.0002_walletrechargeorder_walletsettings_and_more... OK
Applying payments.0004_payment_gateway_provider_registry... OK
Applying financial_operations.0001_initial... OK
Applying rcs_messaging.0001_initial... OK
```

Therefore `distribution_appplatform already exists` did not reproduce on a uniquely named fresh database. The evidence points to a prior interrupted/reused `--keepdb` DB, not duplicate migration execution in the current graph.

## Actual financial test result

```text
Ran 7 tests in 5.644s
FAILED (errors=7)
```

Financial labels attempted:

- `FinancialOperationFoundationTests.test_cross_tenant_actor_is_denied`
- `FinancialOperationFoundationTests.test_idempotent_create_and_conflict`
- `FinancialOperationFoundationTests.test_timeout_path_never_becomes_success`

All stopped in `setUp()` before any FinancialOperation assertion ran. Exact common failure:

```text
django.db.utils.IntegrityError: UNIQUE constraint failed: accounts_user.email
```

The fixtures call `create_user(username=..., password=...)` twice while the custom user table requires unique email and the default email is blank. This is a focused-test fixture defect, not a financial migration, wallet, payment, provider, or RCS execution failure.

## Required coverage state

| Requirement | Result |
| --- | --- |
| creation / lifecycle / valid-invalid transition / idempotency / tenant isolation | blocked before assertion |
| immutable event history | no dedicated test exists |
| outbox creation/rollback | no dedicated test exists |
| provider attempt/failure | no dedicated test exists |
| refund/reversal relationship | no dedicated test exists |
| recharge/payment correlation | no dedicated test exists |
| RBAC / concurrent duplicate request / wallet-ledger non-posting | no dedicated test exists |

## Frontend

No Financial Operations routes, views, templates, navigation entries, detail drawers or frontend tests exist. Existing Financial Super Hub `/billing/wallet/` was not browser-tested in this task. Frontend: **CONDITIONAL**.

## Safe next action

Correct only the focused test fixtures to supply unique fake email values, then rerun the above labels independently against another fresh disposable DB. Add the missing test coverage before considering an active-database migration. No production/application behavior needs to change for this fixture defect.
