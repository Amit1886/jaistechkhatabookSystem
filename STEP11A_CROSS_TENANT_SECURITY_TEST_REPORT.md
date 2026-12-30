# STEP 11A — CROSS-TENANT & REGRESSION SECURITY TEST REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**HEAD Commit:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Phase:** 11A — Tenant Security, Permission Alignment & Inspection API Foundation  

---

## 1. Test Execution Summary Matrix (All Runs Reported Without Omission)

| Suite / Scope | Exact Command | Total | Passed | Failed | Errors | Skipped | Duration | Exit Code | Notes |
|---|---|---|---|---|---|---|---|---|---|
| **Phase 11A Security Suite** | `BILLENTRA_TEST_RUN_ID=phase11a .\.venv\Scripts\python.exe manage.py test core.tests_phase11a_inspect_security --settings=khatapro.test_settings --keepdb -v 2` | `6` | **`6`** | `0` | `0` | `0` | `85.905s` | **`0`** | Verified all 27 entity domains (preview/history/detail A=200/B=404), sub-users, `TenantMembership`, APGS deny, ABAC deny, superuser policy, Portal isolation, recursive FK stripping, cache isolation, P0 IDOR & GAP-2 fixes. |
| **REG 1: GAP-1 & GAP-2 P0 Security** | `BILLENTRA_TEST_RUN_ID=phase11a .\.venv\Scripts\python.exe manage.py test khataapp.tests.test_p0_security_gap1_gap2 --settings=khatapro.test_settings --keepdb -v 2` | `15` | **`15`** | `0` | `0` | `0` | `77.803s` | **`0`** | Ownerless legacy records blocked (`404`); cross-tenant procurement APIs return `403`, never `500`. |
| **REG 2A: Enterprise ABAC, Precedence & Audit** | `BILLENTRA_TEST_RUN_ID=phase11a .\.venv\Scripts\python.exe manage.py test enterprise_control.tests_abac enterprise_control.tests_permission_precedence enterprise_control.tests_security_audit --settings=khatapro.test_settings --keepdb -v 2` | `209` | **`209`** | `0` | `0` | `0` | `243.941s` | **`0`** | All ABAC evaluation, precedence, inheritance, cache invalidation, and security audit tests passed cleanly. |
| **REG 2B: Full `enterprise_control` Discovery** | `BILLENTRA_TEST_RUN_ID=phase11a .\.venv\Scripts\python.exe manage.py test enterprise_control --settings=khatapro.test_settings --keepdb -v 2` | `268` | `209` | `0` | `59` | `0` | `1165.214s` | `1` | Same `209` `TestCase` tests passed; `59` `TransactionTestCase` errors in `enterprise_control.tests` (`ValidationError: username already exists`) & `tests_pos_checkout_auth` (`UNIQUE constraint failed: accounts_user.email`) caused by persistent `--keepdb` rows. **Cold empty DB re-run: NOT VERIFIED.** |
| **REG 3: Core Tenant & CRUD Suite** | `BILLENTRA_TEST_RUN_ID=phase11a .\.venv\Scripts\python.exe manage.py test core.tests --settings=khatapro.test_settings --keepdb -v 2` | `34` | **`34`** | `0` | `0` | `0` | `1715.387s` | **`0`** | Tenant CRUD scoping, company context, IDOR rejection, and ABAC narrowing verified. |
| **REG 4: Billing ABAC/RBAC UI Suites** | `BILLENTRA_TEST_RUN_ID=phase11a .\.venv\Scripts\python.exe manage.py test billing.tests_abac_ui billing.tests_rbac_ui --settings=khatapro.test_settings --keepdb -v 2` | `101` | `25` | `0` | `76` | `0` | `116.138s` | `1` | Pre-existing repo issue: `76` tests failed in `reverse("billing:...")` with `NoReverseMatch` (`152` matches) because `billing/urls.py` (`49` lines, untouched in Phase 11A) does not register `rbac_bulk` / `abac_*` routes; `25` non-URL unit checks passed. **UI route coverage: NOT VERIFIED.** |

### 1.1 Closed-Gate Addendum — Clean DB Follow-Up Verification (`EX-11A-01`, `EX-11A-02`)

While preserving the original `--keepdb` baseline table above verbatim, clean-DB follow-up verification established the exact root cause of `REG 2B` and `REG 4`:

| Exception ID | Follow-Up Command | Total | Passed | Errors | Duration | Exit Code | Root Cause Summary |
|---|---|---:|---:|---:|---:|---:|---|
| **`EX-11A-01`** | `BILLENTRA_TEST_RUN_ID=phase11a_clean_ec .\.venv\Scripts\python.exe manage.py test enterprise_control.tests enterprise_control.tests_pos_checkout_auth --settings=khatapro.test_settings -v 2` | `59` | `0` | `59` | `279.644s` | **`1`** | Reproduced cleanly without `--keepdb`: `accounts/signals.py` `create_default_superadmin` (`post_migrate`) seeds `admin`/`admin@example.com`, colliding with `User.objects.create_user(email="admin@example.com", ...)` inside `RbacWriteTestBase.setUp()` (`51` errors) and `PosCheckoutAuthTests.setUp()` (`8` errors). Unrelated to Phase 11A ([analysis](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/STEP11A_ENTERPRISE_REGRESSION_FAILURE_ANALYSIS.md)). |
| **`EX-11A-02`** | Read-only inspection of `billing/urls.py`, `billing/views.py`, `billing/templates/billing/user_form.html` & `task-10391.log` | `101` | `25` | `76` | `116.138s` | **`1`** | Pre-existing uncommitted Step 2B-B / Step 2C-B handlers (`billing/views.py`), templates, and JS exist while `billing/urls.py` (clean at `9eaa5075`) lacks the 12 `billing:rbac_*`/`abac_*` routes. Unrelated to Phase 11A ([analysis](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/STEP11A_BILLING_REGRESSION_FAILURE_ANALYSIS.md)). |

---

## 2. Security Verification Highlights (`core.tests_phase11a_inspect_security`)

1. **`test_all_entities_positive_a_and_negative_b` (`PASS`):**
   - Executed `162` Tenant A (`200`) + Tenant B (`404`) requests across `preview`, `history`, and `detail` for `supplier`, `customer`, `product`, `purchase_order`, `sales_order`, `purchase_requisition`, `grn`, `purchase_invoice`, `sales_invoice`, `batch`, `warehouse`, `stock_movement`, `payment`, `supplier_payment`, `supplier_advance`, `ledger_account`, `ledger_transaction`, `ledger_entry`, `return_note`, `credit_note`, `quotation`, `supplier_quotation`, `rfq`, `approval`, `reconciliation`, `bank_transaction`, and `business_tenant`.
   - Verified `advanced_details` (internal PK metadata) is omitted for non-admin owners and never leaks across tenants.
   - Verified Tenant A receives `404` for Tenant B's `Warehouse` (`wh_b`), despite `commerce.Warehouse` lacking a direct `owner` column.
2. **`test_subuser_and_tenant_membership_access` (`PASS`):**
   - Verified `sub_allowed` (`User.parent = owner_a`) and `member_user` (`TenantMembership`, no `parent` FK) succeed (`200`) across `/api/inspect/`, `/api/transactions/.../source-explanation/`, `/api/v1/identity/relationships/`, `/api/v1/search/`, and `/api/purchase-automation/drafts/<pk>/`.
   - Verified `member_user` remains blocked (`404`) from Tenant B records, and `sub_denied` receives `403`.
3. **`test_apgs_abac_and_superuser_policies` (`PASS`):**
   - Verified explicit ABAC `deny` rule (`reports_view`) blocks `ledger_transaction` inspection (`403`) even when RBAC allows.
   - Verified explicit APGS `UserPermissionOverride(DENY)` blocks `supplier_advance` inspection (`403`).
   - Verified superuser receives `200` with `advanced_details`.
4. **`test_existing_identity_360_and_draft_api_security` (`PASS`):**
   - Verified fixed `document_relationship_api` returns `404` (previously leaked cross-tenant IDs!) for Tenant B on Tenant A invoices, orders, parties, and ownerless party records.
   - Verified `PurchaseDraftRetrieveAPI` returns controlled `403` (never `500 AttributeError`).
5. **`test_supplier_portal_inspection_isolation` (`PASS`):**
   - Verified Supplier Portal A accesses own `purchase_order` / `purchase_invoice` (`200`) without internal `audit_events` or `advanced_details`, gets `404` on Supplier B (`po_b`), gets `403` on internal ERP types (`ledger_transaction`, `bank_transaction`, `warehouse`), and immediately loses invoice access (`403`) when `PortalPermission(view_invoices=False)` is set.
6. **`test_error_edges_cache_isolation_and_cross_tenant_fk` (`PASS`):**
   - Verified unauthenticated (`401`), forged `entity_type` (`400`), non-numeric ID (`400`), ownerless legacy party (`404`), per-`(user, owner)` cache isolation (`owner_a` warm cache never served to `owner_b` `404` or `sub_denied` `403`), and recursive `_safe_ref` stripping when corrupted `Order.party` or `ThreeWayMatch` FKs point to Tenant A records under a Tenant B parent.
