# Phase 14C — Increment 2: Prioritized Issue Register (P0 / P1 / P2 / P3)

**Date:** 2026-11-15  
**Mode:** READ-ONLY RISK AUDIT & ISSUE IDENTIFICATION  
**Rule:** No fixes applied in this increment.  

---

## 1. Classification Methodology
- **P0 (Critical Blocker):** Financial corruption, data loss, security vulnerability, cross-tenant data leakage.
- **P1 (Workflow Blocker):** Core sales, purchase, inventory, POS, or accounting transactional breakdown.
- **P2 (Operational/Integration Gap):** Missing dedicated UI dashboards, external background service dependencies (Celery/Redis/ffmpeg/hardware), production deployment hardening.
- **P3 (Cosmetic/Usability Gap):** Minor URL aliasing, documentation gaps, developer convenience.

---

## 2. Issues Discovered

### P0 Issues (Critical Blockers)
*None detected.*  
No financial data corruption, active unauthorized tenant leakage, or breaking security exploits were identified.

---

### P1 Issues (Workflow Blockers)
*None detected.*  
All core sales, invoice generation, payment allocation, and inventory transaction flows operate cleanly.

---

### P2 Issues (Operational & Production Readiness Gaps)

#### ISSUE-P2-01: Development Flags Active in Local Settings
- **Affected File:** `khatapro/settings.py`
- **Module:** Core Configuration
- **Reproduction Steps:** Inspect `DEBUG` and `CORS_ALLOW_ALL_ORIGINS`.
- **Observed Result:** `DEBUG = True` and `CORS_ALLOW_ALL_ORIGINS = True`.
- **Expected Result:** Configured to read strictly from environment variables (`os.getenv('DEBUG', 'False') == 'True'`) for production container deployments.
- **Business Impact:** Potential exposure of debug tracebacks and permissive CORS access if deployed directly without overriding environment files.
- **Suggested Fix:** Ensure production docker/k8s deployments supply `DEBUG=False` and strict `CORS_ALLOWED_ORIGINS`.
- **Regression Tests Required:** Verify error pages render 500.html without traceback when `DEBUG=False`.

#### ISSUE-P2-02: Video Studio Server-Side Rendering Daemon Dependency
- **Affected File:** `video_studio/tasks.py` / `video_studio/views.py`
- **Module:** `video_studio`
- **Reproduction Steps:** Request high-resolution video timeline rendering in production environment without ffmpeg installed.
- **Observed Result:** Requires host system `ffmpeg` binary and asynchronous worker to render MP4 video streams.
- **Expected Result:** Graceful fallback or prerequisite check in UI when ffmpeg daemon is not present.
- **Business Impact:** Video render jobs may stall if external multimedia tooling is omitted on the host server.
- **Suggested Fix:** Add a health-check probe in `video_studio` to disable rendering with an informational UI banner if `ffmpeg` is missing.
- **Regression Tests Required:** Unit test video render dispatcher with and without mock ffmpeg.

#### ISSUE-P2-03: Asynchronous Scheduled Report Delivery Queue Requirement
- **Affected File:** `reports/tasks.py` / `reports/models.py`
- **Module:** `reports`
- **Reproduction Steps:** Configure `ScheduledReportDelivery` without running Celery Beat and worker.
- **Observed Result:** Scheduled emails/PDF reports will not fire automatically on desktop mode without active cron/scheduler.
- **Expected Result:** Transparent documentation and fallback mechanism for desktop users.
- **Business Impact:** Scheduled reports rely on external queue infrastructure.
- **Suggested Fix:** Provide local desktop cron runner or in-process scheduled timer.
- **Regression Tests Required:** Verify manual "Send Now" button triggers immediate report delivery.

---

### P3 Issues (Minor Gaps & Usability)

#### ISSUE-P3-01: Standalone Route Aliasing for Sub-Modules
- **Affected File:** `khatapro/urls.py`
- **Module:** `warehouse`, `products`, `procurement`, `ledger`
- **Reproduction Steps:** Navigate directly to `/warehouse/` or `/products/` root URLs.
- **Observed Result:** URL resolves via `commerce/warehouses/` or `/api/products/` rather than an isolated top-level root.
- **Expected Result:** Top-level friendly URL aliases for streamlined navigation.
- **Business Impact:** Minimal; users access these features through the main sidebar navigation.
- **Suggested Fix:** Add explicit redirect aliases from `/warehouse/` to `/commerce/warehouses/`.
- **Regression Tests Required:** Confirm HTTP 302 redirect for legacy route queries.

#### ISSUE-P3-02: SMS Recharge Route Explicit Subpath
- **Affected File:** `sms_center/urls.py`
- **Module:** `sms_center`
- **Reproduction Steps:** Request `/settings/sms/recharge/` directly.
- **Observed Result:** Returns 404 because active endpoint is `/settings/sms/recharge/checkout/`.
- **Expected Result:** Route alias or redirect from `/settings/sms/recharge/` to `/settings/sms/recharge/checkout/`.
- **Business Impact:** Minor; navigation buttons currently link to the correct checkout endpoint.
- **Suggested Fix:** Add redirect pattern `path("recharge/", views.create_recharge_checkout)`.
- **Regression Tests Required:** Confirm `/settings/sms/recharge/` resolves cleanly.

---

## 3. Summary of Issue Counts
- **P0:** 0
- **P1:** 0
- **P2:** 3
- **P3:** 2

