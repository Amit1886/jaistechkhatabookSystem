# TASK 24873-R8 — Regression Report

## 1. Command Executed
```powershell
.\.venv\Scripts\python.exe manage.py test commerce.tests_share_24824 commerce.tests_exports_24829 --settings=khatapro.test_settings --keepdb --verbosity 2
```

## 2. Results
- `Ran 8 tests in 19.028s`
- Status: `OK`
- Test database: `C:\Users\hp\AppData\Local\Temp\billentra-isolated-tests\django-test-15720.sqlite3`
- System check: `System check identified no issues (0 silenced).`

## 3. Verified Test Cases (8/8 Passed)
1. `test_csv_and_xlsx_export_regression` (`commerce.tests_share_24824`) — `ok`
2. `test_expired_and_tampered_tokens_rejected` (`commerce.tests_share_24824`) — `ok`
3. `test_missing_subscription_redirects_to_upgrade_and_preserves_existing_share` (`commerce.tests_share_24824`) — `ok`
4. `test_purchase_order_authorization_and_unentitled_redirects` (`commerce.tests_share_24824`) — `ok`
5. `test_sales_voucher_tenant_isolation` (`commerce.tests_share_24824`) — `ok`
6. `test_share_lifecycle_persistent_revocation_and_cache_clear` (`commerce.tests_share_24824`) — `ok`
7. `test_unauthenticated_and_non_owner_branch_gating` (`commerce.tests_share_24824`) — `ok`
8. `test_all_commerce_csv_and_xlsx_exports_with_isolation_and_formula_safety` (`commerce.tests_exports_24829`) — `ok`
