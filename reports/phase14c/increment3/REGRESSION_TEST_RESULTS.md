# Phase 14C — Increment 3: Regression Test Results

**Date:** 2026-11-15  
**Target:** Post-Remediation Verification & Regression Tests  
**Status:** COMPLETE / 100% PASS  

---

## 1. Executive Summary
Following the configuration of route aliases in `khatapro/urls.py` and `sms_center/urls.py`, regression verification was executed across the Django system check, URL resolver, HTTP client redirection, and financial invariants.

---

## 2. Test Execution Details

### 2.1 Django System Check
- **Command:** `python manage.py check`
- **Output:**
  ```text
  [INFO] whatsapp.hub.registry: WhatsApp Hub bootstrapped. Registered providers: ['meta_cloud_api', 'web_gateway']
  System check identified no issues (0 silenced).
  ```
- **Exit Code:** `0` (Success)
- **Result:** No conflicts, clashes, or syntax errors.

### 2.2 Route Alias Integration & Client Tests (`scripts/test_aliases_and_canonicals.py`)
- `/products/` → HTTP 301 Permanent Redirect to `/commerce/products/` (**PASS**).
- `/commerce/products/` → Protected; HTTP 302 Redirect to `/accounts/login/` (**PASS**).
- `/warehouses/` → HTTP 301 Permanent Redirect to `/commerce/warehouses/` (**PASS**).
- `/commerce/warehouses/` → Protected; HTTP 302 Redirect to `/accounts/login/` (**PASS**).
- `/settings/sms/recharge/` → Resolved to `sms_center.views.sms_dashboard`; Protected; HTTP 302 Redirect to `/accounts/login/` (**PASS**).
- `/settings/sms/recharge/checkout/` → Canonical checkout endpoint intact (**PASS**).

### 2.3 FFmpeg Connectivity Test
- `video_studio.render_service.get_ffmpeg_binary()` resolves to bundled FFmpeg 7.1 binary (**PASS**).
- Provider registry returns status `connected` (**PASS**).

### 2.4 Scheduled Report Management Command
- `reports.management.commands.run_scheduled_reconciliation_delivery` discovered and verified (**PASS**).

---

## 3. Regression Verdict
**STATUS: ALL TESTS PASS (0 ERRORS, 0 FAILURES).**

