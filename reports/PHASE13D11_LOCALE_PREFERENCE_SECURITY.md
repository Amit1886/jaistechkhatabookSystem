# PHASE 13D-11 — LOCALE PREFERENCE SECURITY & RESOLUTION ARCHITECTURE

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 13D-11 Multilingual Production Hardening  

---

## 1. Authoritative 5-Tier Preference Resolution Architecture

In Phase 13D-11, the authoritative locale resolution order was hardened to prevent preference clobbering, stale cookie desynchronization, and cross-tenant leakage:

- **Tier 1: Explicit Interactive User Choice (Session & Cookie):**
  When a user actively changes their language via the UI dropdown or API endpoint, the request session (`request.session['django_language']`) and cookie (`request.COOKIES['django_language']`) take immediate precedence.
- **Tier 2: Authenticated User Preference (`SettingValue` for `user_language`):**
  When no interactive session cookie is provided (e.g. fresh browser session, API call without cookie, or mobile client), the user's persistent `SettingValue` is loaded.
- **Tier 3: Tenant Default Language (`Tenant.metadata['default_language']`):**
  When a user belongs to a tenant organization and has set no individual preference, the tenant's configured default language applies.
- **Tier 4: Browser `Accept-Language` Header Negotiation:**
  Standard HTTP content negotiation matching client preferences against registered enabled languages.
- **Tier 5: Configured System Fallback (`'en'`):**
  Deterministic fallback ensuring the application never raises unhandled exceptions.

---

## 2. Preference Synchronization & Security Hardening
- **Automatic Preference Write-Back:**
  In `UniversalLocaleMiddleware`, whenever an authenticated user presents an explicit interactive cookie/session change, the middleware updates their persistent `SettingValue` profile automatically. This guarantees that user choices persist across subsequent page refreshes, new device logins, and multi-worker requests.
- **Strict User & Tenant Isolation:**
  Preference updates are strictly scoped by `owner=user` and `tenant=tenant`. Verified with automated isolation test `scripts/test_locale_preference_security.py` where User A (`mr`) and User B (`gu`), and Tenant 1 (`gu`) and Tenant 2 (`mr`), retained complete operational isolation with zero preference bleed.
- **Malicious Code / Injection Sanitization:**
  All input codes are stripped, lowercased, and strictly validated against `is_supported_language()`. Injection attempts such as `"invalid; DROP TABLE"` are safely rejected and defaulted to `'en'`.
- **CSRF & API Authentication:**
  The API endpoint `/settings/api/locale/preference/` requires CSRF authentication on web requests and rejects unsupported language codes with standard HTTP 400.

