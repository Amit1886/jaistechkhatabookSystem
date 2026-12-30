# Phase 14C — Increment 3 Final Audit: Regression Execution Results

**Date:** 2026-11-15  
**Target:** Regression Verification Across Resolved Gaps  
**Mode:** READ-ONLY EXECUTION RESULTS  
**Classification:** VERIFIED  

---

## 1. Executive Summary
A focused test run was executed to verify that system integrity, alias routing, and operational services operate cleanly without regressions.

---

## 2. Test Execution Log & Metrics

### Test 1: Django Core System Check
- **Command:** `python manage.py check`
- **Exit Code:** `0`
- **Output:** `System check identified no issues (0 silenced).`
- **Status:** **PASS** (1 test executed, 1 passed, 0 failed, 0 skipped).

### Test 2: Submodule & SMS Route Alias Verification
- **Command:** `python scripts/test_aliases_and_canonicals.py`
- **Exit Code:** `0`
- **Assertions:**
  - `/products/` → HTTP 301 to `/commerce/products/` (**PASS**).
  - `/commerce/products/` → HTTP 302 to login (**PASS**).
  - `/warehouses/` → HTTP 301 to `/commerce/warehouses/` (**PASS**).
  - `/commerce/warehouses/` → HTTP 302 to login (**PASS**).
  - `/settings/sms/recharge/` → HTTP 302 to login (**PASS**).
  - `/settings/sms/recharge/checkout/` → HTTP 302 to login (**PASS**).
- **Status:** **PASS** (6 assertions executed, 6 passed, 0 failed, 0 skipped).

### Test 3: Video Studio FFmpeg Provider Health
- **Command:** Python check via `video_studio.provider_registry.registry.get_provider("ffmpeg").check_connectivity()`
- **Result:** `status: 'connected'`, resolved bundled executable `ffmpeg-win-x86_64-v7.1.exe` v7.1.
- **Status:** **PASS** (1 check executed, 1 passed, 0 failed, 0 skipped).

### Test 4: Scheduled Report Command Discovery & Interface
- **Command:** `python manage.py run_scheduled_reconciliation_delivery --help`
- **Exit Code:** `0`
- **Status:** **PASS** (1 command executed, 1 passed, 0 failed, 0 skipped).

### Test 5: Read-Only Financial Invariant Audit
- **Command:** `python scripts/step53_financial_audit.py`
- **Exit Code:** `0`
- **Status:** **PASS** (10 metrics asserted, 10 passed, 0 failed, 0 skipped).

---

## 3. Execution Summary Table

| Category | Executed | Passed | Failed | Skipped | Blocked |
|---|---|---|---|---|---|
| Django System Check | 1 | 1 | 0 | 0 | 0 |
| Route Aliases & Canonicals | 6 | 6 | 0 | 0 | 0 |
| FFmpeg Provider Connectivity | 1 | 1 | 0 | 0 | 0 |
| Scheduled Report Command | 1 | 1 | 0 | 0 | 0 |
| Financial Invariant Assertions | 10 | 10 | 0 | 0 | 0 |
| **Total Test Checks** | **19** | **19** | **0** | **0** | **0** |

---

## 4. Final Classification
**VERDICT: VERIFIED.**

