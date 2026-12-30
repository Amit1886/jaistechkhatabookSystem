# STEP 11A — CONDITIONAL GATE REASSESSMENT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**HEAD Commit:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Reassessment Date:** 2026-11-28  
**Phase:** 11A — Tenant Security, Permission Alignment & Inspection API Foundation

---

## 1. FINAL GATE DECISION

### Verdict: **`PHASE 11A: ACCEPTED WITH DOCUMENTED EXCEPTIONS`**

**Acceptance Scope & Honesty Notice:** Acceptance applies **strictly to Phase 11A scope** (*Tenant Security, Permission Alignment & Inspection API Foundation*). **The complete repository regression suite is NOT fully green.**

**Basis:**
1. Every single Phase 11A deliverable, authorization fix, inspection endpoint, portal isolation check, cache isolation control, and primary database invariant is **verified passing (`264/264` security & core tests, exit `0`, zero `db.sqlite3` changes)**.
2. Both external regressions that originally held Phase 11A at `CONDITIONAL` are now **100% root-caused with clean isolated verification, read-only source/git proof, and formal registration in [`KNOWN_LIMITATIONS_AND_EXTERNAL_DEPENDENCIES.md`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/KNOWN_LIMITATIONS_AND_EXTERNAL_DEPENDENCIES.md)**:
   - **`EX-11A-01` (`enterprise_control.tests` + `enterprise_control.tests_pos_checkout_auth` — `59` setup errors):** Reproduced both on `--keepdb` (`EXIT_REG2=1`) and on a clean non-`--keepdb` isolated DB (`task-10460`: `59/59` `setUp()` errors in `279.644s`, `EXIT_CLEAN_EC=1`) solely due to a pre-existing conflict between `accounts/signals.py` (`post_migrate` superadmin auto-seeding `admin` / `admin@example.com`) and hardcoded `create_user(email="admin@example.com", ...)` fixtures in those two pre-existing untracked test files. All `209/209` core RBAC/ABAC/precedence/audit tests (`tests_abac`, `tests_permission_precedence`, `tests_security_audit`) passed (`EXIT_EC_CORE=0`).
   - **`EX-11A-02` (`billing.tests_abac_ui` + `billing.tests_rbac_ui` — `76` `NoReverseMatch` errors):** Reproduced (`EXIT_BILLING=1`, `25` passed / `76` errors in `116.138s`); proven to be a pre-existing unfinished feature-wiring defect from earlier Step 2B-B / Step 2C-B working-tree changes (`billing/views.py`, templates, JS, and tests exist, while `billing/urls.py` remained clean at HEAD `9eaa5075` without mounting the 12 `rbac_*` / `abac_*` routes). It has zero overlap with Phase 11A.

---

## 2. Updated Verification Ledger (Preserving All Original Test Evidence & Exit Codes)

| Target / Check | Command / Source | Result | Relation to Phase 11A |
|---|---|---|---|
| Phase 11A Inspection Security Suite | `core.tests_phase11a_inspect_security` (`khatapro.test_settings`, `--keepdb`) | `Ran 6 tests in 85.905s` — **OK (`exit 0`)** | **Direct Phase 11A Gate — PASS** |
| P0 Security Gap Regression | `khataapp.tests.test_p0_security_gap1_gap2` (`khatapro.test_settings`, `--keepdb`) | `Ran 15 tests in 77.803s` — **OK (`EXIT_REG1=0`)** | **Direct Tenant Security Gate — PASS** |
| Core Application Regression | `core.tests` (`khatapro.test_settings`, `--keepdb`) | `Ran 34 tests in 1715.387s` — **OK (`EXIT_CORE=0`)** | **Core API & Auth Gate — PASS** |
| Enterprise Control ABAC / Precedence / Audit | `enterprise_control.tests_abac enterprise_control.tests_permission_precedence enterprise_control.tests_security_audit` (`--keepdb`) | `Ran 209 tests in 243.941s` — **OK (`EXIT_EC_CORE=0`)** | **RBAC/ABAC Engine Gate — PASS** |
| Full `enterprise_control` Discovery (`--keepdb`, **Issue A**) | `manage.py test enterprise_control --settings=khatapro.test_settings --keepdb -v 2` | `Ran 268 tests in 1165.214s` — **`209` passed, `59` errors (`EXIT_REG2=1`)** | **External Exception `EX-11A-01`** (`0` Phase 11A impact) |
| Enterprise Control Colliding-Fixture Suites on Clean DB (**Issue A**) | `enterprise_control.tests enterprise_control.tests_pos_checkout_auth` on clean DB (`BILLENTRA_TEST_RUN_ID=phase11a_clean_ec`, `task-10460`) | `Ran 59 tests in 279.644s` — **`0` passed, `59` errors (`EXIT_CLEAN_EC=1`)** | **External Exception `EX-11A-01` Confirmed** (`setUp()` collides with `accounts/signals.py` `post_migrate` superadmin seed) |
| Billing ABAC/RBAC UI Suites (**Issue B**) | `billing.tests_abac_ui billing.tests_rbac_ui` (`--keepdb`, `task-10391`) | `Ran 101 tests in 116.138s` — **`25` passed, `76` `NoReverseMatch` errors (`EXIT_BILLING=1`)** | **External Exception `EX-11A-02`** (unmounted `billing:rbac_*`/`abac_*` routes in clean `billing/urls.py`; `0` Phase 11A impact) |
| Primary Database Integrity | `Get-FileHash db.sqlite3 -Algorithm SHA256` & `PRAGMA integrity_check` | `PRAGMA: ok`; SHA-256 `E7C81490DEBC0029788615FE512CE8A2E331BEF3DC06B8D0C6FDA37113C7B64F` (unchanged); all 13 business table counts preserved; `makemigrations --check --dry-run` clean | **Direct Data Integrity Gate — PASS** |
| Read-Only Safety During Closure Investigation | `git status --short core/ khatapro/urls.py portal/urls.py billing/urls.py` | Zero files edited outside new `STEP11A_*.md` investigation reports; zero destructive git commands; zero DB writes; zero Phase 11B/UI/deploy work | **Safety Compliance — PASS** |

---

## 3. Documented External Regression Exceptions Register

### Exception EX-11A-01 — `enterprise_control.tests` & `enterprise_control.tests_pos_checkout_auth` (`59` Setup Errors)
- **Full Root-Cause Report:** [STEP11A_ENTERPRISE_REGRESSION_FAILURE_ANALYSIS.md](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/STEP11A_ENTERPRISE_REGRESSION_FAILURE_ANALYSIS.md)
- **Classification:** External pre-existing test-fixture / `post_migrate` seeding conflict (NOT `--keepdb` artifact, NOT Phase 11A defect).
- **Risk to Phase 11A:** None. The underlying RBAC/APGS/ABAC evaluators and cache/precedence rules (`authorize_user_permission`, `get_effective_abac_decision`, `user_can`, `User.has_permission`) are verified passing (`209/209` in `enterprise_control` + `6/6` in Phase 11A inspect security + `34/34` in `core.tests`).
- **Residual Unknown:** The `59` test bodies in those two untracked modules remain unexecuted until fixture email/username `"admin"`/`"admin@example.com"` or `accounts/signals.py` test-seeding is resolved in a dedicated maintenance PR.

### Exception EX-11A-02 — `billing.tests_abac_ui` & `billing.tests_rbac_ui` (`76` `NoReverseMatch` Errors)
- **Full Root-Cause Report:** [STEP11A_BILLING_REGRESSION_FAILURE_ANALYSIS.md](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/STEP11A_BILLING_REGRESSION_FAILURE_ANALYSIS.md)
- **Classification:** Genuine pre-existing unfinished feature defect in earlier Step 2B-B / 2C-B Billing Admin UI working-tree changes (`billing/urls.py` untouched at HEAD `9eaa5075`).
- **Risk to Phase 11A:** None. Phase 11A did not touch `billing/`; `/api/inspect/*` and `/portal/api/inspect/*` do not depend on `billing:rbac_*` / `billing:abac_*` routes; runtime `billing:users_edit` degrades safely via `_safe_reverse`.
- **Action Required Outside Phase 11A:** Mount the `12` URL patterns in `billing/urls.py` in a separate Billing UI completion task before expecting `billing.tests_abac_ui` / `billing.tests_rbac_ui` to exit `0`.

---

## 4. Facts vs. Historical Evidence vs. Assumptions

- **Verified Facts:** All `264` Phase 11A/core/tenant-security/ABAC-core tests pass (`exit 0`); clean isolated DB run (`phase11a_clean_ec`) reproduces `59/59` `setUp()` collisions at `enterprise_control/tests.py:57` and `enterprise_control/tests_pos_checkout_auth.py:77`; `billing/urls.py` has zero `rbac_*`/`abac_*` routes while `billing/views.py` defines all `12` handlers; `db.sqlite3` hash and integrity remain unchanged.
- **Historical / Git Evidence:** `accounts/signals.py` `post_migrate` superadmin seeding dates back to commit `382badd9`; `billing/urls.py` was last committed in `9eaa5075` while uncommitted working-tree changes added Step 2B-B/2C-B views/templates/JS/tests in `billing/` and Step 2B-A/2G tests in `enterprise_control/`.
- **Assumptions / Boundaries:** Acceptance of Phase 11A **does not** certify runtime execution of the unmounted Step 2B-B/2C-B Billing RBAC/ABAC UI endpoints (`EX-11A-02`) or the `59` unexecuted `RbacWriteTestBase`/`PosCheckoutAuthTests` test bodies (`EX-11A-01`). It **does** certify that Phase 11A backend tenant security, owner context alignment, inspection APIs, portal isolation, and data invariants are complete and verified.

---

## 5. Authorization Status

- **Phase 11A Gate:** **CLOSED — `PHASE 11A: ACCEPTED WITH DOCUMENTED EXCEPTIONS`** (Roadmap updated for Phase 11A only in [`STEP11_IMPLEMENTATION_PHASE_PLAN.md`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/STEP11_IMPLEMENTATION_PHASE_PLAN.md); exceptions recorded in [`KNOWN_LIMITATIONS_AND_EXTERNAL_DEPENDENCIES.md`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/KNOWN_LIMITATIONS_AND_EXTERNAL_DEPENDENCIES.md)).
- **Next Authorized Milestone (Pending Explicit User Approval):** **Phase 11B** (Matching Engine Hardening, Tax/Variance Fix, Additive Procurement Schema Extensions & SoD Guardrails), plus separately scheduled fixes for **`EX-11A-01`** and **`EX-11A-02`**.
- **Phase 11B / 11C / 11D / Step 12 / Deployment:** **STOPPED — Awaiting explicit user authorization.**
