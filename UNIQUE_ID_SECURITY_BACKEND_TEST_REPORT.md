# UNIQUE ID SECURITY BACKEND TEST REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Test Module:** `khataapp.tests.test_p0_security_gap1_gap2`  
**Database:** Isolated SQLite test DB (`C:\Users\hp\AppData\Local\Temp\billentra-isolated-tests\django-test-6236.sqlite3`)  
**Command:** `python manage.py test khataapp.tests.test_p0_security_gap1_gap2 -v 2`  
**Outcome:** `Ran 15 tests in 64.940s — OK` (`Exit code: 0`, `0` failures, `0` errors, `0` skipped)  

---

## 1. Test Case Execution Results (15 / 15 Passed)

### Group A — `TestGap1OwnerlessPartyAccess` (7 Tests)

| Test Method | Purpose | Observed Result |
| :--- | :--- | :--- |
| `test_superuser_can_access_ownerless_party` | Superuser accesses ownerless party (`/app/party/view/<id>/`) | `ok` (`HTTP 200/302`) |
| `test_superuser_can_access_ownerless_transaction` | Superuser accesses transaction on ownerless party (`/app/transactions/view/<id>/`) | `ok` (`HTTP 200/302`) |
| `test_tenant_a_can_access_own_party` | Normal tenant accesses own party (positive control) | `ok` (`HTTP 200/302`) |
| `test_tenant_a_can_access_own_transaction` | Normal tenant accesses own transaction (positive control) | `ok` (`HTTP 200/302`) |
| `test_tenant_a_cannot_access_ownerless_party` | Normal tenant denied ownerless party (`Not Found: /app/party/view/2/`) | `ok` (`HTTP 404`) |
| `test_tenant_a_cannot_access_transaction_linked_to_ownerless_party` | Normal tenant denied ownerless transaction (`Not Found: /app/transactions/view/1/`) | `ok` (`HTTP 404`) |
| `test_unauthenticated_redirects_for_party_view` | Unauthenticated user redirected by `@login_required` | `ok` (`HTTP 302`) |

### Group B — `TestGap2ProcurementApiPermission` (8 Tests)

| Test Method | Purpose | Observed Result |
| :--- | :--- | :--- |
| `test_authorized_supplier_get_returns_200` | Owner accesses own supplier (`/api/suppliers/1/`) | `ok` (`HTTP 200`) |
| `test_cross_tenant_supplier_get_returns_403_not_500` | User B GET on User A's supplier (`Forbidden: /api/suppliers/1/`) | `ok` (`HTTP 403`) |
| `test_cross_tenant_supplier_put_returns_403_not_500` | User B PUT on User A's supplier (`Forbidden: /api/suppliers/1/`) | `ok` (`HTTP 403`) |
| `test_cross_tenant_supplier_delete_returns_403_not_500` | User B DELETE on User A's supplier (`Forbidden: /api/suppliers/1/`) | `ok` (`HTTP 403`) |
| `test_no_attribute_error_on_cross_tenant_access` | Confirms no `AttributeError` raised on cross-tenant access | `ok` (`HTTP 403`) |
| `test_cross_tenant_supplier_product_get_returns_403_not_500` | User B GET on User A's SupplierProduct (`Forbidden: /api/supplier-products/1/`) | `ok` (`HTTP 403`) |
| `test_cross_tenant_supplier_product_put_returns_403_not_500` | User B PUT on User A's SupplierProduct (`Forbidden: /api/supplier-products/1/`) | `ok` (`HTTP 403`) |
| `test_cross_tenant_supplier_product_delete_returns_403_not_500` | User B DELETE on User A's SupplierProduct (`Forbidden: /api/supplier-products/1/`) | `ok` (`HTTP 403`) |

---

## 2. Django System Check

- `System check identified no issues (0 silenced).`
