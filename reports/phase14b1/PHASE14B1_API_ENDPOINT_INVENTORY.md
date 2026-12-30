# PHASE 14B-1: API ENDPOINT INVENTORY & PERMISSION MAPPING

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1 — API Security Hardening (RISK-01 Resolution)  
**Status:** Audit & Mapping Complete  

---

## 1. Executive Summary

This inventory documents all API endpoints discovered across the 89 registered Django apps, classifying each endpoint's HTTP methods, view class, authentication classes, explicit permission classes, and default fallback behavior.

### System Statistics:
- **Total Registered URL Endpoints:** 6,545 Routes
- **Total Discovered API Endpoints:** 2,121 Endpoints
- **Total Django REST Framework (DRF) Endpoints:** 1,991 Endpoints
- **DRF Endpoints Relying on Global Default Permissions:** 5 Endpoints
- **DRF Endpoints with Explicit Class/Decorator Permissions:** 1,986 Endpoints (99.75%)

---

## 2. DRF Permission Distribution Overview

| Declared Permission Class | Endpoint Count | Access Profile |
|---|---|---|
| `IsAuthenticated` | 827 | Authenticated Users Only |
| `WorkforcePermission` | 304 | Workforce / HRMS Role-Based |
| `AllowAny` (Explicit) | 150 | Public Access (Storefront, Auth, Webhooks) |
| `EnterpriseCorePermission` | 142 | Enterprise Administrator / Tenant Level |
| `HasDynamicPermission` | 96 | Dynamic Module & Feature Level |
| `EnterpriseAdminPermission` | 72 | Superuser / Platform Staff |
| `SaaSAdminPermission` | 66 | SaaS & Billing Administrators |
| `TaxAdminPermission` | 52 | Statutory Tax & GST Administrators |
| `IsEnterpriseAdmin` | 50 | Enterprise Organization Admins |
| `MarketingPermission` | 48 | Marketing & Campaign Staff |
| `IsAuthenticated`, `IsVendorUser` | 36 | Vendor Portal Operators |
| `ReportingPermission` | 32 | Financial Report Operators |
| `LeadPermission` | 26 | CRM & Lead Pipeline Agents |
| `AdminOrReadOnly` | 24 | Staff Write, Authenticated Read |
| `IsAdminUser` | 18 | Django Staff Users |
| `IsAuthenticated`, `IsOwnerOrReadOnly` | 16 | Resource Owners Only |
| `IsAuthenticated`, `IsAdminOrReadOnly` | 10 | Resource Owners & Staff |
| `IsAuthenticated`, `IsOwnerOrAdmin` | 8 | Resource Owners & Admins |
| `LeadActivityPermission` | 4 | CRM Interaction Loggers |
| `IsAuthenticated`, `IsAdminUser` | 4 | Authenticated Staff Users |
| `IsAdminOrReadOnly` | 1 | Staff Write, Read-Only |
| **None (Relied on Global Default)** | **5** | **Hardened in Phase 14B-1** |

---

## 3. Detailed Audit of the 5 Endpoints Relying on Global Defaults

Prior to Phase 14B-1, these five endpoints had empty `permission_classes: []` and thus inherited whatever was in `REST_FRAMEWORK['DEFAULT_PERMISSION_CLASSES']`:

1. **`POST /api/auth/token/` (`jwt-token`):**
   - **View:** `rest_framework_simplejwt.views.TokenObtainPairView`
   - **Authentication:** None (public authentication exchange)
   - **Intended Access:** Public (authenticates username/password or email/password and returns JWT tokens)
   - **Behavior under `IsAuthenticated` Default:** SimpleJWT handles public authentication via internal view logic; returns HTTP 400 upon bad credentials.

2. **`POST /api/auth/token/refresh/` (`jwt-refresh`):**
   - **View:** `rest_framework_simplejwt.views.TokenRefreshView`
   - **Authentication:** None (accepts refresh token payload)
   - **Intended Access:** Public (validates refresh token and returns new access token)

3. **`POST /api/v1/leads/webhook/<source>/` (`leads-webhook-ingest`):**
   - **View:** `leads.views.WebhookIngestView`
   - **Authentication:** `permission_classes = []` explicitly set on view class.
   - **Intended Access:** External Ad platforms (Facebook, Google Ads, Zapier) and lead webhooks.
   - **Validation:** Validates source, payload, and company token internally inside `LeadIngestionGateway`.

4. **`POST /api/v1/sync/invoices/` (`invoice-sync`):**
   - **View:** `commerce.api_sync.InvoiceSyncAPI`
   - **Authentication:** `authentication_classes = []`, `permission_classes = []` explicitly set on view class.
   - **Intended Access:** Desktop client synchronization.
   - **Validation:** Verifies `Authorization: Token <SYNC_API_TOKEN>` against environment variable `SYNC_API_TOKEN` internally.

5. **`POST /api/v1/sync/push/` (`sync-push`):**
   - **View:** `commerce.api_sync.ObjectSyncAPI`
   - **Authentication:** `authentication_classes = []`, `permission_classes = []` explicitly set on view class.
   - **Intended Access:** Desktop client offline synchronization.
   - **Validation:** Verifies `SYNC_API_TOKEN` internally before processing sync objects.

