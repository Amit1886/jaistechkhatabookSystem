# PHASE 14B-1.5: ENDPOINT COVERAGE & ARCHITECTURAL RECONCILIATION

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.5 — Security Evidence Verification  
**Mode:** Strict Read-Only Audit  

---

## 1. Executive Summary & Endpoint Discrepancy Reconciliation

During the Phase 14B-1 audit, the automated URL scanner discovered:
- **Total Registered URL Patterns:** 6,545 Routes
- **Total Discovered API Endpoints:** 2,121 Endpoints
- **Total DRF Endpoints:** 1,991 Endpoints
- **Difference (Non-DRF API Endpoints):** **130 Endpoints**

### Why does this difference exist?
The 130 non-DRF endpoints represent HTTP endpoints mounted under `/api/` prefixes that are implemented as standard Django `View` classes, function-based views (`@require_GET`, `@require_POST`, `@login_required`), or custom JSON webhook receivers rather than inheriting from `rest_framework.views.APIView` or `rest_framework.viewsets.ViewSet`.

Because DRF's `REST_FRAMEWORK['DEFAULT_PERMISSION_CLASSES']` setting *only* applies to classes that derive from `APIView`, these 130 endpoints operate outside the DRF permission pipeline and must be audited independently.

---

## 2. Quantitative Endpoint Breakdown

| Endpoint Sub-Category | Count | Framework / Engine | Default Permission Mechanism |
|---|---|---|---|
| **DRF Endpoints with Explicit Permissions** | **1,986** | Django REST Framework | View-level `permission_classes = [...]` |
| **DRF Endpoints Inheriting Global Default** | **5** | Django REST Framework | `REST_FRAMEWORK['DEFAULT_PERMISSION_CLASSES']` |
| **Non-DRF Django Function/Class Endpoints** | **130** | Django Core / Custom JSON | Decorators (`@login_required`, HMAC checks) |
| **Total API Endpoints** | **2,121** | Mixed Architecture | Full Security Perimeter |

---

## 3. DRF Endpoints Inheriting Global Default Verification

The 5 endpoints inheriting DRF global defaults were verified in live requests:
1. `api/auth/token/` (`jwt-token`): SimpleJWT TokenObtainPairView (Public credential exchange).
2. `api/auth/token/refresh/` (`jwt-refresh`): SimpleJWT TokenRefreshView (Public refresh token exchange).
3. `api/v1/leads/webhook/<str:source>/` (`leads-webhook-ingest`): WebhookIngestView (Explicit empty perms, internal company/lead validation).
4. `api/v1/sync/invoices/` (`invoice-sync`): InvoiceSyncAPI (Explicit empty perms, internal `SYNC_API_TOKEN` verification).
5. `api/v1/sync/push/` (`sync-push`): ObjectSyncAPI (Explicit empty perms, internal `SYNC_API_TOKEN` verification).

Prior to Phase 14B-1, unannotated endpoints like `/api/enterprise/dashboard/` defaulted to `AllowAny`. Under the hardened `IsAuthenticated` default, unannotated endpoints return **HTTP 403 Forbidden** to anonymous requests.

