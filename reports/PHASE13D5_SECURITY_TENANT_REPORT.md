# PHASE 13D-5: SECURITY & TENANT ISOLATION REPORT

## Executive Summary
Localization configuration must adhere strictly to the platform's multi-tenant isolation, RBAC/ABAC permissions, and session/JWT security boundaries.

---

## 1. Tenant & Preference Isolation
- **SettingValue Ownership:** Language preferences are keyed strictly by authenticated `user` and `tenant` in the database.
- **No Cross-Tenant Visibility:** An anonymous or non-member request cannot query or modify another tenant's regional profile or language configuration.
- **CSRF & Token Protection:**
  - Web views enforce CSRF token validation.
  - REST API endpoints (`/api/`, `/settings/api/`) authenticate via `rest_framework_simplejwt.authentication.JWTAuthentication`.

---

## 2. Disabled Language Guardrails
- **Language Registry Rule:** Languages marked with `enabled: False` in `core_settings/language_registry.py` (e.g. Arabic `ar`) are strictly blocked from being set as the active runtime language in production.
- **Verified Behavior:** Requests with `Accept-Language: ar-SA` or payload `{"language": "ar"}` safely fall back to `en` without crashing or returning 500 errors.

---

## 3. Translation Factory Catalog Security
- **Approval RBAC:** Approving, rejecting, or compiling translation catalogs requires staff/admin permissions. Regular tenants and unprivileged staff are blocked with HTTP 403 / `PermissionDenied`.

