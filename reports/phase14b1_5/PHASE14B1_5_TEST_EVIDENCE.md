# PHASE 14B-1.5: AUTOMATED TEST EVIDENCE & LOG REGISTER

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.5 — Security Evidence Verification  
**Mode:** Strict Read-Only Audit  

---

## 1. Executive Summary

This document records the exact commands, execution logs, and output results of automated test suites executed to verify Phase 14B-1 security hardening.

---

## 2. Test Execution Log Register

### Suite 1: Multilingual Preference Security & Anti-Tampering
- **Command:** `.\.venv\Scripts\python.exe scripts/test_locale_preference_security.py`
- **Output:**
  ```
  --- Test 1: Multi-User Language Preference Isolation ---
  PASS: User A is 'mr', User B is 'gu' (Strict Isolation).

  --- Test 2: Multi-Tenant Default Language Isolation ---
  PASS: Tenant 1 default is 'gu', Tenant 2 default is 'mr' (Zero Cross-Tenant Leakage).

  --- Test 3: Anonymous User, Cookie Expiry & Fallback Safety ---
  PASS: Anonymous user without cookie resolves to default: 'en'.
  PASS: Anonymous user with cookie resolves to 'mr'.
  PASS: Injection/invalid code safely rejected and defaulted to 'en'.

  --- Test 4: API Preference Update Security & Response ---
  PASS: Authenticated API preference update succeeds and sets cookie.
  PASS: Unsupported language rejected with HTTP 400.

  ALL PREFERENCE SECURITY & MULTI-TENANT ISOLATION TESTS PASSED (4/4)!
  ```

### Suite 2: Complete ERP User Journeys (All 4 Languages)
- **Command:** `.\.venv\Scripts\python.exe scripts/test_complete_erp_user_journeys.py`
- **Results:**
  - Sales Journey (Dashboard, Customers, Products, Invoices, Ledger): 20/20 route checks returned **HTTP 200 OK**.
  - Purchase Journey (Suppliers, Purchase Report, Stock Summary, Ledger): 16/16 route checks returned **HTTP 200 OK**.
  - Reports & PDF Export (Sales, Outstanding, Roj Namcha, Trial Balance, PDF): 16/16 route checks returned **HTTP 200 OK** + 4/4 Unicode PDFs compiled successfully.
  - POS & Self-Checkout: 12/12 route checks returned **HTTP 200 OK**.
  - **Overall Result:** 100% Passed (0 Errors, 0 Failures).

### Suite 3: Direct API Security & Desktop Sync Ingestion
- **Live Ingestion Checks Executed:**
  - `POST /api/v1/sync/invoices/` (no token) -> HTTP 401 Unauthorized
  - `POST /api/v1/sync/invoices/` (invalid token) -> HTTP 401 Unauthorized
  - `POST /api/v1/sync/push/` (no token) -> HTTP 401 Unauthorized
  - `POST /api/v1/sync/push/` (invalid token) -> HTTP 401 Unauthorized
  - `POST /api/v1/payments/razorpay/webhook/1/` (bad sig) -> HTTP 400 Bad Request
  - `POST /api/shipping/shiprocket/webhook/1/` (missing secret) -> HTTP 400 Bad Request
  - `GET /api/enterprise/dashboard/` (anonymous) -> HTTP 403 Forbidden

