# BILLENTRA ERP/SaaS — KNOWN LIMITATIONS & EXTERNAL DEPENDENCIES

**Audit Date:** 2026-11-05  
**Audit Scope:** Real-World Hardware, External Gateways, and Live Provider Status

---

## 1. Physical Hardware Integrations & Testing Truth

In compliance with testing honesty rules, the following physical hardware dependencies are documented:

| Hardware Type | Software Integration Status | Physical Testing Limitation | Production Readiness |
|---|---|---|---|
| **Barcode Scanner (USB/Bluetooth)** | **Fully Implemented.** Native keyboard-wedge event listener with inter-character timing detection and barcode API resolver. | Verified via simulated 60 scans/sec stress test and DOM keyboard events. Physical USB scanner hardware attachment was not verified. | Ready for any standard USB/BT HID scanner. |
| **Receipt Printer (58mm / 80mm)** | **Fully Implemented.** Supports both browser-based thermal printing (`window.print()`) and ESC/POS raw socket driver fallback. | Tested via browser print preview and graceful driver fallback. No physical ESC/POS serial/USB hardware attached. | Browser printing works out-of-the-box. Direct serial printing requires configuring port in settings. |
| **Cash Drawer (RJ11)** | **Fully Implemented.** Shift reconciliation, opening float, Pay-In/Pay-Out, and cash variance tracking with manager approval. | No physical RJ11 pulse drawer connected to trigger drawer kick out. | Fully operational via POS shift workflow. |
| **Customer-Facing Display (VFD / Secondary Screen)** | **Fully Implemented.** Dedicated web URL `/pos/display/<id>/` polling live cart state, GST, discounts, and payment status with zero internal cost leakage. | Web-based secondary screen tested via HTTP. Physical 2-line VFD serial pole display was not tested. | Secondary monitor/tablet mode works out-of-the-box. |

---

## 2. External Third-Party Providers & Credentials

| Provider / Channel | Integration Status | Active Credentials in Sandbox | Required Action for Live Use |
|---|---|---|---|
| **Razorpay Gateway** | Implemented with webhook HMAC verification, order generation, and duplicate settlement protection. | Configured in Test Mode (`rzp_test_*`). | Replace with live API keys in `.env` for production card/UPI payments. |
| **WhatsApp Hub** | Implemented dual provider architecture (`meta_cloud_api` and `web_gateway`) with Central Wallet debiting. | Stubbed / unauthenticated in local sandbox. | Add valid Meta Cloud API access tokens or connect Web Gateway QR. |
| **SMS Center** | Implemented with Central Wallet per-message debiting, delivery logs, and idempotency. | Configured with simulated gateway driver. | Add live DLT-approved SMS gateway credentials in production. |
| **Google RBM (RCS)** | Implemented with rich card, carousel tariffs, and automatic failure refund. | Unconfigured provider status handled gracefully. | Register Google RBM partner credentials when enabling RCS. |

---

## 3. Financial Analytics & Profit Accuracy Notice
- **Gross Profit vs. Revenue:** Billed revenue is never labeled as net profit.
- **Cost Price Benchmark:** Where catalog items lack an explicit `cost_price`, the system defaults to an estimated benchmark (`price * 0.70`). The Retail BI engine reports these separately as `verified_gross_profit` vs. `estimated_gross_profit`. Merchants should enter actual purchase rates on catalog items for 100% verified accounting.

---

## 4. Documented Test & Feature Exception Register (Added 2026-11-28 — Phase 11A Closure)

The following pre-existing repository defects are formally registered as external regression exceptions documented during **Phase 11A** closure (`PHASE 11A: ACCEPTED WITH DOCUMENTED EXCEPTIONS`). The complete repository test suite is **not** fully green until these separate items are resolved outside Phase 11A:

| Exception ID | Component / Suites Affected | Observed Error & Exit Evidence | Verified Root Cause | Scope / Status |
|---|---|---|---|---|
| **`EX-11A-01`** | `enterprise_control.tests` (`51` errors) & `enterprise_control.tests_pos_checkout_auth` (`8` errors) | `Ran 59 tests in 279.644s` — `FAILED (errors=59)`, `EXIT_CLEAN_EC=1` on fresh isolated DB (`phase11a_clean_ec`), matching `EXIT_REG2=1` (`59` errors / `209` passed out of `268` in `1165.214s`) under `--keepdb`. Errors: `ValidationError: ['A user with that username already exists (case-insensitive).']` & `sqlite3.IntegrityError: UNIQUE constraint failed: accounts_user.email`. | [`accounts/signals.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/accounts/signals.py#L18-L43) `create_default_superadmin` (`@receiver(post_migrate)`) unconditionally seeds `admin`/`admin@example.com` during initial test migrations and after each `TransactionTestCase` DB `flush`, colliding with hardcoded `User.objects.create_user(email="admin@example.com", ...)` in `RbacWriteTestBase.setUp()` and `PosCheckoutAuthTests.setUp()`. | **OPEN — Pre-Existing / Unrelated to Phase 11A.** Separate remediation required (guard `post_migrate` superadmin creation in tests or update colliding fixtures). See [`STEP11A_ENTERPRISE_REGRESSION_FAILURE_ANALYSIS.md`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/STEP11A_ENTERPRISE_REGRESSION_FAILURE_ANALYSIS.md). |
| **`EX-11A-02`** | `billing.tests_abac_ui` (`51` errors) & `billing.tests_rbac_ui` (`25` errors) | `Ran 101 tests in 116.138s` — `25` passed, `FAILED (errors=76)`, `EXIT_BILLING=1`. All `76` errors raise `NoReverseMatch` for `billing:abac_*` / `billing:rbac_*` route names. | Pre-existing uncommitted Step 2B-B / Step 2C-B RBAC/ABAC Admin UI handlers in `billing/views.py`, templates (`user_form.html`), JS (`rbac_abac_ui.js`), and UI tests were created without mounting the `12` `rbac_*`/`abac_*` URL patterns in [`billing/urls.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/billing/urls.py) (untouched since commit `9eaa5075`). | **OPEN — Pre-Existing Product Defect / Unrelated to Phase 11A.** Separate Billing feature remediation required (mount routes in `billing/urls.py` and re-run suites). See [`STEP11A_BILLING_REGRESSION_FAILURE_ANALYSIS.md`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/STEP11A_BILLING_REGRESSION_FAILURE_ANALYSIS.md). |

