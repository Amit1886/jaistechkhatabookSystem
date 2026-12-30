# PHASE 14B-1: PUBLIC ENDPOINT JUSTIFICATION REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1 — API Security Hardening (RISK-01 Resolution)  
**Status:** Validated  

---

## 1. Executive Summary

With `REST_FRAMEWORK['DEFAULT_PERMISSION_CLASSES'] = ('rest_framework.permissions.IsAuthenticated',)` active, any endpoint granting public access must provide explicit functional and architectural justification.

This report documents every public API category, why `AllowAny` is necessary, and what secondary defense mechanisms exist to prevent abuse.

---

## 2. Public Endpoint Registry & Justification Matrix

### Category 1: User Authentication & Onboarding
- **Endpoints:**
  - `POST /api/login/` (`mobileapi.views.login_api`): Mobile user credential exchange.
  - `POST /api/auth/token/` (`SimpleJWT TokenObtainPairView`): JWT access/refresh token generation.
  - `POST /api/auth/token/refresh/` (`SimpleJWT TokenRefreshView`): JWT access token refresh.
  - `POST /api/auth/otp/start/` (`storefront.views.auth_start_otp`): Customer phone OTP dispatch.
  - `POST /api/auth/otp/verify/` (`storefront.views.auth_verify_otp`): Customer phone OTP verification.
- **Justification:** Unauthenticated clients must be able to authenticate and establish a session or receive tokens.
- **Secondary Defense:** Brute-force throttling via `core_settings.rate_limit.RateLimitMiddleware` (max 5-10 requests/minute on auth routes).

### Category 2: Public Storefront & Product Browsing
- **Endpoints:**
  - `GET /api/home/` (`mobileapi.views.app_home`): Service health & API discovery directory.
  - `GET /api/v1/subscription/plans/` (`subscription.views.PlanViewSet`): Public SaaS pricing plans.
  - `GET /api/v1/studio/fonts/`, `GET /api/v1/studio/icons/`, `GET /api/v1/studio/stickers/`: Public marketing assets and stickers used in free web design canvas.
- **Justification:** Prospective customers, mobile apps, and guest shoppers must view products and pricing before creating an account.
- **Secondary Defense:** Read-only HTTP `GET` methods only. All modification actions (`POST`, `PUT`, `DELETE`) require authenticated staff/admin roles.

### Category 3: External Payment & Logistics Webhooks
- **Endpoints:**
  - `POST /api/v1/payments/razorpay/webhook/<int:vendor_id>/`: Razorpay payment capture webhook.
  - `POST /api/shipping/shiprocket/webhook/<int:vendor_id>/`: Shiprocket order fulfillment tracking.
  - `POST /api/v1/leads/webhook/<str:source>/`: Lead capture from ad platforms.
  - `POST /api/whatsapp/webhook/`: WhatsApp Cloud API notification inbound hooks.
- **Justification:** Third-party webhook providers (Razorpay, Shiprocket, Meta) cannot send user session cookies or JWT tokens.
- **Secondary Defense:** Webhook HMAC SHA256 cryptographic signature verification. Payloads failing signature checks are rejected immediately with HTTP 400/401.

### Category 4: Desktop Offline Synchronization
- **Endpoints:**
  - `POST /api/v1/sync/invoices/` (`commerce.api_sync.InvoiceSyncAPI`)
  - `POST /api/v1/sync/push/` (`commerce.api_sync.ObjectSyncAPI`)
- **Justification:** Desktop Electron/C# clients perform batch synchronization using machine-to-machine shared tokens.
- **Secondary Defense:** Explicit verification of `Authorization: Token <SYNC_API_TOKEN>` against encrypted environment secrets. Missing or mismatched tokens receive HTTP 401 Unauthorized.

