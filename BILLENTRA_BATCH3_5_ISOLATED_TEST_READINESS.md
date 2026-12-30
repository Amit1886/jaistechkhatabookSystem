# Batch 3.5 Isolated Test Readiness

**Final status: BLOCKED — not safe to execute yet.**

## Static configuration evidence

`khatapro.test_settings` configures its test database outside the repository:

```text
%TEMP%\billentra-isolated-tests\base-<BILLENTRA_TEST_RUN_ID>.sqlite3
%TEMP%\billentra-isolated-tests\django-test-<BILLENTRA_TEST_RUN_ID>.sqlite3
```

It resolves the imported primary database path and exits if the test database would equal that path. This is a useful database-path guard. A future test run must set a new unique `BILLENTRA_TEST_RUN_ID` and capture the resolved paths before executing.

## Safety gaps that prevent execution

`test_settings.py` imports the normal settings first and only overrides `DATABASES`. It does not itself set an explicit fail-closed provider adapter, remove loaded environment credentials, or globally disable every provider/network dispatcher. `khatapro.settings` reads `.env` and provider-related values during import.

Accordingly, static inspection cannot prove all of the following required guarantees:

- no production credentials are loaded;
- no real provider adapter can be selected by a focused test;
- no outbound message/provider call can occur;
- no cash-wallet or channel-credit debit service can be reached.

The unresolved active database lock independently prohibits starting a new Python test process. Thus no isolated migration or governance test was launched.

## Required readiness closure before one test run

1. Confirm through Restart Manager that PID 17616 and all other processes have released `db.sqlite3`.
2. Record active DB SHA-256 and read-only integrity result.
3. Establish a dedicated test-only environment with a fresh `BILLENTRA_TEST_RUN_ID`, provider/network adapters explicitly mocked or disabled, no production credential environment variables, and demo/no-dispatch guards.
4. Print and verify the resolved base/test DB paths differ from the active project database.
5. Then execute one isolated migration/test workflow. Do not apply `rcs_messaging.0002_messaging_governance` to the active database.
