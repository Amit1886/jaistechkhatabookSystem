# STEP 11A — BILLING ABAC/RBAC UI REGRESSION FAILURE ANALYSIS (ISSUE B)

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**HEAD Commit:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Investigation Date:** 2026-11-28  
**Mode:** Strictly Read-Only Diagnosis (Zero File/Route/Test/DB Mutations)

---

## 1. Executive Conclusion

1. **Test Outcome Observed (`task-10391`):**
   - Command: `.\.venv\Scripts\python.exe manage.py test billing.tests_abac_ui billing.tests_rbac_ui --settings=khatapro.test_settings -v 2` (with `--keepdb` on `phase11a`)
   - Result: `Ran 101 tests in 116.138s` — `25` passed, **`FAILED (errors=76)`**, **`EXIT_BILLING=1`**.
   - Every single one of the `76` errors is `django.urls.exceptions.NoReverseMatch` when resolving `"billing:<route_name>"`.
2. **Exact Root Cause:**
   - Pre-existing working-tree changes in `billing/` implemented the Step 2B-B (Interactive RBAC) and Step 2C-B (Visual ABAC) backend views (`billing/views.py`), templates (`billing/templates/billing/user_form.html` + partials `_abac_*.html`, `_rbac_*.html`), static JS/CSS (`billing/static/billing/js/rbac_abac_ui.js`, `billing/static/billing/css/rbac_abac_ui.css`), and two untracked test suites (`billing/tests_abac_ui.py`, `billing/tests_rbac_ui.py`), **but never mounted the 12 URL patterns in `billing/urls.py`**.
   - `billing/urls.py` remains **100% unmodified from HEAD (`9eaa5075`)** (`49` lines total, containing zero `rbac_*` or `abac_*` routes).
3. **Relation to Phase 11A & Product Impact:**
   - **100% unrelated to Phase 11A.** Phase 11A did not modify any file in `billing/`.
   - **Genuine pre-existing unfinished feature defect outside Phase 11A:** While `billing.views.users_edit` (`billing/views.py:2088-2102`) uses `_safe_reverse(...)` (`lines 121-125`) so the user-edit page itself renders without crashing (empty `data-*-url=""` attributes), the interactive RBAC and ABAC endpoints (`GET/POST /billing/users/<id>/rbac/...` and `/billing/users/<id>/abac/...`) are unreachable at runtime until `billing/urls.py` mounts them.

---

## 2. Exact Missing Route Names & Failure Distribution (`76` Errors)

### 2.1 `NoReverseMatch` Route Counts (`task-10391` Log)

| Missing URL Name (`billing:<name>`) | Failing Test Calls | Handler Already Defined in `billing/views.py` | Documented HTTP Method & Path in View Docstring |
|---|---:|---|---|
| `abac_rule_create` | 27 | `abac_rule_create` (line `857`) | `POST /billing/users/<id>/abac/rule/create/` |
| `rbac_permissions` | 11 | `rbac_permissions` (line `408`) | `POST /billing/users/<id>/rbac/permissions/` |
| `rbac_bulk` | 10 | `rbac_bulk` (line `469`) | `POST /billing/users/<id>/rbac/bulk/` |
| `abac_payload` | 6 | `abac_payload` (line `833`) | `GET /billing/users/<id>/abac/` |
| `abac_rule_update` | 5 | `abac_rule_update` (line `932`) | `POST /billing/users/<id>/abac/rule/update/` |
| `abac_test` | 4 | `abac_test` (line `1116`) | `POST /billing/users/<id>/abac/test/` |
| `abac_explain` | 4 | `abac_explain` (line `1165`) | `GET /billing/users/<id>/abac/explain/` |
| `rbac_role` | 3 | `rbac_role` (line `611`) | `POST /billing/users/<id>/rbac/role/` |
| `rbac_matrix` | 3 | `rbac_matrix` (line `384`) | `GET /billing/users/<id>/rbac/matrix/` |
| `abac_rule_delete` | 2 | `abac_rule_delete` (line `1014`) | `POST /billing/users/<id>/abac/rule/delete/` |
| `abac_rule_duplicate` | 1 | `abac_rule_duplicate` (line `1061`) | `POST /billing/users/<id>/abac/rule/duplicate/` |
| **Total Failing Calls** | **76** | *(plus `rbac_reset` at line `548`)* | `POST /billing/users/<id>/rbac/reset/` (also unmounted in `billing/urls.py`, referenced via `_safe_reverse` in `users_edit` line `2091`) |

### 2.2 Affected Test Suites & Classes

- **`billing.tests_abac_ui` (`51` errors):**
  - `AbacUiBuilderTests` (14): `test_10`–`test_23`
  - `AbacUiExplanationTests` (8): `test_40`–`test_47`
  - `AbacUiRegressionTests` (3): `test_80_rbac_controls_still_work`, `test_81_role_assignment_still_works_alongside_abac`, `test_82_rendering_writes_nothing` *(note `test_80` and `test_81` call `rbac_*` URLs, which accounts for `49` `abac_*` + `2` `rbac_*` = `51` errors)*
  - `AbacUiRenderingTests` (1): `test_5_abac_payload_endpoint_is_one_batched_read`
  - `AbacUiScopeTests` (6): `test_30`–`test_35`
  - `AbacUiSecurityTests` (18): `test_50`–`test_65`, `test_68`–`test_69`
  - `AbacUiSerialisationTests` (1): `test_76_abac_badges_cover_every_state`
- **`billing.tests_rbac_ui` (`25` errors):**
  - `RbacUiBulkTests` (6), `RbacUiDragDropTests` (3), `RbacUiIndividualTests` (4), `RbacUiRegressionTests` (2), `RbacUiRenderingTests` (2), `RbacUiRoleTests` (3), `RbacUiSecurityTests` (5)
- **Passing Tests (`25/101`):**
  - Tests in those two modules that render `billing:users_edit` directly (e.g., `test_1`–`test_4`, `test_6` in `AbacUiRenderingTests`), inspect static assets/source invariants (`test_66`, `test_67`), or test serialization helpers (`test_70`–`test_75`, `test_77`, `test_83`–`test_84`) passed because they never call `self.url(name)` -> `reverse("billing:" + name, ...)`.

*(Observation during source inspection: `billing/tests_abac_ui.py` lines `470` and `481` also define `test_36_another_sellers_rule_never_reaches_this_payload` and `test_37_seller_id_from_the_body_is_ignored` at module indentation rather than inside `AbacUiScopeTests`, so Django discovers `101` total tests instead of `103`.)*

---

## 3. Git History & Working-Tree Proof (`billing/`)

1. **`billing/urls.py` is Clean Against HEAD:**
   - `git status --short billing/` shows **no entry** for `billing/urls.py`.
   - `git log -n 5 --oneline -- billing/urls.py`:
     - `9eaa5075 feat(wallet): Step 33 Central Wallet real Razorpay gateway integration and manual credit fix`
     - `e1294e69 Update project with latest platform features`
     - `ee28dca6 latest update fix render deploy`
     - `829f5a88 Updated Django code from PythonAnywhere`
     - `ea365163 first commit`
   - Inspection of `billing/urls.py` (`lines 1–49`) confirms only `dashboard`, `commerce_dashboard`, `users_manage`, `users_create`, `users_edit`, `impersonate_stop`, checkout/plan routes, `feature_matrix*`, and `wallet/` routes exist. Neither `billing/urls.py` nor `khatapro/urls.py` mounts any `rbac_*` or `abac_*` pattern.
2. **Pre-Existing Uncommitted Step 2B-B / 2C-B Feature Work in `billing/`:**
   - `git status --short billing/` shows:
     - Modified (`M`): `billing/forms.py`, `billing/hierarchy.py`, `billing/templates/billing/base.html`, `billing/templates/billing/choose_plan.html`, `billing/templates/billing/history.html`, `billing/templates/billing/plan_management.html`, `billing/templates/billing/user_form.html`, `billing/templates/billing/users_list.html`, `billing/tests.py`, `billing/views.py`.
     - Untracked (`??`): `billing/static/` (including `billing/static/billing/js/rbac_abac_ui.js` labeled `STEP 2C-B`), `billing/templates/billing/_abac_builder_modal.html`, `_abac_drawer.html`, `_abac_test_modal.html`, `_rbac_state_button.html`, `_rbac_state_control.html`, `billing/test_razorpay_config.py`, `billing/tests_abac_ui.py`, `billing/tests_rbac_ui.py`.
   - Inside `billing/views.py` (`lines 2088–2102`), `users_edit` deliberately calls `_safe_reverse(...)` (`lines 121–125`) so that opening `/billing/users/<user_id>/edit/` degrades gracefully when URLs are missing instead of raising HTTP 500.
   - Inside `billing/tests_abac_ui.py:70-71` (`AbacUiTestBase.url`) and `billing/tests_rbac_ui.py` (`RbacUiTestBase.url`), the test helpers call strict `reverse("billing:" + name, kwargs={"user_id": self.member.id})`, immediately surfacing the missing `billing/urls.py` mounts as `76` `NoReverseMatch` errors.

---

## 4. Evidence Classification & Relation to Phase 11A

| Category | Finding |
|---|---|
| **Verified Facts** | - `billing/urls.py` (`49` lines) is clean against `HEAD` (`9eaa5075`) and contains zero `rbac_*` or `abac_*` patterns.<br>- `billing/views.py` defines all `12` handlers (`rbac_matrix`, `rbac_permissions`, `rbac_bulk`, `rbac_reset`, `rbac_role`, `abac_payload`, `abac_rule_create`, `abac_rule_update`, `abac_rule_delete`, `abac_rule_duplicate`, `abac_test`, `abac_explain`) with URL docstrings matching the test expectations.<br>- `billing/templates/billing/user_form.html:236-247` binds all `12` URLs as `data-*-url` attributes populated by `_safe_reverse` in `billing/views.py:2088-2102`, consumed by `billing/static/billing/js/rbac_abac_ui.js`.<br>- `task-10391` recorded `101` tests (`25` passed, `76` `NoReverseMatch` errors, `EXIT_BILLING=1`). |
| **Historical / Git Evidence** | - Commit `9eaa5075` (latest commit on `billing/urls.py`) added Central Wallet URLs; Step 2B-B / 2C-B changes were left in the uncommitted working tree across `billing/views.py`, templates, static assets, and `tests_{abac,rbac}_ui.py` without committing or updating `billing/urls.py`. |
| **Assumptions / Non-Claims** | - Because the `76` view endpoints are unmounted, end-to-end HTTP behavior of those `76` test methods cannot pass until `billing/urls.py` mounts the `12` routes; those `76` test bodies remain unverified pending route mounting outside Phase 11A. |

**Attribution to Phase 11A:** **Zero.** Phase 11A neither created, modified, nor broke any file in `billing/`. It IS a **genuine pre-existing unfinished product defect** for Billing's interactive RBAC/ABAC Admin UI (`Step 2B-B` / `Step 2C-B`), unrelated to Phase 11A global record inspection and tenant security.

---

## 5. Remediation Guidance (Outside Phase 11A Scope)

To close this pre-existing defect separately from Phase 11A:
1. Review and mount the `12` `billing:rbac_*` and `billing:abac_*` patterns in `billing/urls.py` pointing to the existing handlers in `billing/views.py` (`lines 384–1165`).
2. Re-run `billing.tests_abac_ui` and `billing.tests_rbac_ui` (and indent `test_36_*`/`test_37_*` in `billing/tests_abac_ui.py` under `AbacUiScopeTests` if intended to execute).
