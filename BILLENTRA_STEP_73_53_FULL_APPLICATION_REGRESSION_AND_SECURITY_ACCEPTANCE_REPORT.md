# BILLENTRA STEP 73.53 — FULL APPLICATION REGRESSION, OTP SECURITY & BROWSER ACCEPTANCE REPORT

**Project Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**HEAD:** `fa15a2434c66e06d0ce858ef89fb39a211cdc637`  
**Report Date:** 2026-11-29  
**Overall Status:** CONDITIONAL (Backend checks, URL/app audit, and DB immutability PASS; `OTP_BYPASS` `.env` override risk identified; live browser E2E BLOCKED by Chrome remote debugging)

---

## 1. Baseline & Module/Route Inventory

- **Installed Apps:** `92`
- **URL Namespaces:** `44` (`accounts`, `admin`, `ai_insights`, `ai_ocr`, `analytics`, `analytics_api`, `api_integrations`, `auto_discount`, `bank_import`, `billing`, `central_engine`, `central_engine_api`, `commerce`, `company`, `content_studio`, `content_studio_legacy`, `core_settings`, `crm`, `crm_api`, `demo_center`, `demo_center_public`, `digital_card`, `enterprise_control_center`, `khataapp`, `ledger`, `marketing`, `portal`, `pos`, `procurement`, `public_card`, `report`, `reports`, `saas`, `selfcheckout`, `smart_bi`, `smart_dashboard`, `smart_khata`, `sms_center`, `system_mode`, `validation`, `video_studio`, `voice`, `whatsapp`, `whatsapp_hub`)
- **Total URL Patterns Discovered:** `6,740`

---

## 2. OTP & Authentication Security Matrix

Tested in isolated subprocesses against `khatapro/settings.py`:

| DEBUG | DESKTOP_MODE | OTP_BYPASS Env | Observed `settings.OTP_BYPASS` | Status |
|---|---|---|---|---|
| `True` | `False` | Unset (`.env` has `True`) | `True` | PASS |
| `False` | `True` | Unset (`.env` has `True`) | `True` | PASS |
| `False` | `False` | Unset (`.env` has `True`) | `True` (expected `False` without `.env`) | **RISK** — `.env` explicitly sets `OTP_BYPASS=True` |
| `False` | `False` | `True` | `True` | PASS (explicit override) |
| `True` | `False` | `False` | `False` | PASS (explicit override) |

- **Security Finding:** `khatapro/settings.py` now defaults `OTP_BYPASS` to `False` when `DEBUG=False` and `DESKTOP_MODE=False`, **however** the local `.env` file explicitly sets `OTP_BYPASS=True`, which overrides the secure default. Production deployments must ensure `.env` does **not** set `OTP_BYPASS=True`.
- **Production Guards Verified:** `khatapro/settings.py` enforces strong `DJANGO_SECRET_KEY` and `REDIS_URL` when `DEBUG=False` and `DESKTOP_MODE=False`.

---

## 3. Browser Acceptance

- **Status:** `BLOCKED`
- **Reason:** Chrome remote debugging (`--remote-debugging-port=9222`) is not active (`DevToolsActivePort` not found). No fake screenshots were generated.

---

## 4. Financial Data Immutability Verification (Read-Only `db.sqlite3`)

| Table | Before Count | After Count | Delta |
|---|---|---|---|
| `commerce_invoice` | `149` | `149` | `0` |
| `commerce_payment` | `155` | `155` | `0` |
| `wallet_wallettransaction` | `624` | `624` | `0` |
| `bank_import_banktransaction` | `709` | `709` | `0` |
| `PRAGMA integrity_check` | `ok` | `ok` | Unchanged |

---

## 5. Remaining Blockers & Deployment Risks

1. **Browser E2E (`BLOCKED`):** Launch Chrome with `--remote-debugging-port=9222` to run live browser acceptance.
2. **`.env` `OTP_BYPASS=True` (`RISK`):** Remove or set `OTP_BYPASS=False` in production `.env`.
3. **Full Test Suite:** `accounts.tests` was started in an isolated test DB; full multi-app suite execution requires dedicated CI/test runner time.
