# PHASE 14A-6: API & FLUTTER INTEGRATION AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14A — Complete ERP Discovery & Production Readiness Audit  
**Mode:** Strict Read-Only Audit  

---

## 1. Executive Summary

This audit assesses the REST API architecture, mobile/Flutter integration endpoints, JWT authentication mechanisms, serialization safety, rate-limiting, and error localization across Billentra's 81 API namespaces.

---

## 2. API Topology & Architectural Layers

Billentra exposes APIs across three primary layers:
1. **DRF Core APIs (`/api/v1/`):** Enterprise data endpoints covering commerce, inventory, khata, CRM, and tenant administration.
2. **Mobile Client APIs (`/mobileapi/`):** Optimized, low-payload JSON endpoints tailored for Flutter and mobile application synchronization.
3. **Dynamic API Engine (`core/dynamic_api/service.py`):** Schema-driven dynamic endpoints for configurable metadata and custom fields.

---

## 3. Findings & Risks

### [Finding API-01] Global `AllowAny` DRF Default Permission
- **Location:** `khatapro/settings.py`
- **Classification:** **P1 — High Risk**
- **Detail:** As documented in SEC-01, API endpoints must explicitly declare permission classes. A complete scan of `mobileapi` and `commerce` serializers shows that while major endpoints enforce authentication, certain utility endpoints in legacy addons lack explicit permission decorators.

### [Finding API-02] Token Expiry & Refresh Pipeline
- **Authentication:** Supported via `rest_framework_simplejwt` and `FastAPIAccessTokenAuthentication`.
- **Status:** **Ready with Conditions**
- **Detail:** Short-lived access tokens with rotating refresh tokens are configured. Token blacklisting is active. Ensure mobile client handles silent background refresh before access token expiry (typically 15-30 minutes).

### [Finding API-03] API Localization & Header Scoping
- **Implementation:** `core_settings/locale_middleware.py` & `core_settings/locale_api_views.py`.
- **Status:** **Production Ready**
- **Detail:** API requests honor the `Accept-Language` header. Error responses and validation messages are returned in the requested language (`en`, `hi`, `mr`, `gu`) with appropriate fallback.

