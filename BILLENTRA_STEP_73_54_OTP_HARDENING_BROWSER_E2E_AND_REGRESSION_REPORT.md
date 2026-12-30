# BILLENTRA STEP 73.54 — OTP HARDENING, PLAYWRIGHT BROWSER E2E & REGRESSION REPORT

**Project Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**HEAD:** `fa15a2434c66e06d0ce858ef89fb39a211cdc637`  
**Report Date:** 2026-11-29  
**Overall Status:** CONDITIONAL (Production `OTP_BYPASS` fail-closed hardening **PASS**; Playwright managed Chromium launched without port 9222; 6/11 browser workflows captured, 5/11 timed out; financial data 100% immutable)

---

## 1. OTP Production Fail-Closed Hardening (`khatapro/settings.py`)

Added fail-closed guard in `khatapro/settings.py` (lines 82–85):
```python
if not DEBUG and not DESKTOP_MODE and OTP_BYPASS:
    raise ImproperlyConfigured(
        "Production security violation: OTP_BYPASS=True is forbidden when DEBUG=False and DESKTOP_MODE=False."
    )
```

### Verified 6-Case Matrix (Isolated Subprocesses)

| DEBUG | DESKTOP_MODE | OTP_BYPASS Env | Observed | Expected | Status |
|---|---|---|---|---|---|
| `True` | `False` | Unset | `True` | `True` | **PASS** |
| `False` | `True` | Unset | `True` | `True` | **PASS** |
| `False` | `False` | Unset (`.env` has `True`) | `REJECTED` (`ImproperlyConfigured`) | `REJECTED` | **PASS** |
| `False` | `False` | `True` | `REJECTED` (`ImproperlyConfigured`) | `REJECTED` | **PASS** |
| `False` | `False` | `False` | `False` | `False` | **PASS** |
| `True` | `False` | `False` | `False` | `False` | **PASS** |

---

## 2. Playwright-Managed Browser Acceptance (No Chrome Port 9222)

- **Technology:** Playwright (`playwright.sync_api`) + managed Chromium `153.0.8010.12` against `manage.py runserver 127.0.0.1:18080 --noreload` (terminated cleanly after run).
- **Console Errors:** `3`

| Workflow | URL | Status | Title / Outcome | Screenshot |
|---|---|---|---|---|
| `01_login` | `/accounts/login/` | `200` | `Login` (**PASS**) | `step73_54_screenshots/01_login.png` |
| `02_dashboard` | `/` | `200` | `Billentra - Smart Billing. Easy Business.` (**PASS**) | `step73_54_screenshots/02_dashboard.png` |
| `03_products` | `/commerce/products/` | `200` | Redirected to `/accounts/login/?next=/commerce/products/` (unauthenticated) | `step73_54_screenshots/03_products.png` |
| `04_parties_customers` | `/app/parties/` | `404` | `Page not found at /app/parties/` (**FAIL**) | `step73_54_screenshots/04_parties_customers.png` |
| `05_invoices` | `/commerce/invoices/` | `200` | Redirected to `/accounts/login/?next=/commerce/invoices/` (unauthenticated) | `step73_54_screenshots/05_invoices.png` |
| `06_daybook` | `/reports/day-book/` | `200` | Redirected to `/accounts/login/?next=/reports/day-book/` (unauthenticated) | `step73_54_screenshots/06_daybook.png` |
| `07_pos` | `/pos/` | `TIMEOUT` | 20s `domcontentloaded` timeout (**FAIL**) | — |
| `08_banking` | `/bank-import/` | `TIMEOUT` | 20s `domcontentloaded` timeout (**FAIL**) | — |
| `09_wallet` | `/wallet/` | `TIMEOUT` | 20s `domcontentloaded` timeout (**FAIL**) | — |
| `10_whatsapp_hub` | `/whatsapp/hub/` | `TIMEOUT` | 20s `domcontentloaded` timeout (**FAIL**) | — |
| `11_add_order` | `/commerce/add-order/` | `TIMEOUT` | 20s `domcontentloaded` timeout (**FAIL**) | — |

---

## 3. Financial Data Immutability (`db.sqlite3`, Read-Only)

| Table | Before | After | Delta |
|---|---|---|---|
| `commerce_invoice` | `149` | `149` | `0` |
| `commerce_payment` | `155` | `155` | `0` |
| `wallet_wallettransaction` | `624` | `624` | `0` |
| `bank_import_banktransaction` | `709` | `709` | `0` |
| `PRAGMA integrity_check` | `ok` | `ok` | Unchanged |

---

## 4. Changed Files

1. `khatapro/settings.py` — Added `ImproperlyConfigured` guard when `not DEBUG and not DESKTOP_MODE and OTP_BYPASS` (backed up to `khatapro_settings.py.bak`).
2. `BILLENTRA_STEP_73_54_OTP_HARDENING_BROWSER_E2E_AND_REGRESSION_REPORT.md` — Created this report.
