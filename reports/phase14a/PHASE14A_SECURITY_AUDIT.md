# PHASE 14A-3: SECURITY & HARDENING AUDIT REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14A — Complete ERP Discovery & Production Readiness Audit  
**Mode:** Strict Read-Only Audit  

---

## 1. Executive Summary

This security audit inspects Django settings, middleware pipelines, authentication backends, session configurations, API authorization defaults, CSRF protection, and endpoint exposure across the 89 registered apps.

---

## 2. Security Findings & Risk Analysis

### [Finding SEC-01] REST Framework Default Permission is `AllowAny`
- **Location:** `khatapro/settings.py` (`REST_FRAMEWORK['DEFAULT_PERMISSION_CLASSES'] = ['rest_framework.permissions.AllowAny']`)
- **Evidence:** Captured directly in `reports/phase14a_security_settings.json`.
- **Classification:** **P1 — High Risk (Architectural)**
- **Impact:** Any new or unadorned DRF API endpoint that omits `@permission_classes([IsAuthenticated])` or `permission_classes = [IsAuthenticated]` becomes publicly readable and writable by anonymous internet clients.
- **Remediation Recommendation:** Change global `DEFAULT_PERMISSION_CLASSES` to `['rest_framework.permissions.IsAuthenticated']` and explicitly whitelist public endpoints (e.g. login, webhook, public storefront) with `@permission_classes([AllowAny])`.

### [Finding SEC-02] Production Security Flags Inactive in Current Settings
- **Location:** `khatapro/settings.py`
- **Evidence:**
  - `DEBUG = True`
  - `SECURE_SSL_REDIRECT = False`
  - `SESSION_COOKIE_SECURE = False`
  - `CSRF_COOKIE_SECURE = False`
  - `SECURE_HSTS_SECONDS = 0`
  - `CORS_ALLOW_ALL_ORIGINS = True`
- **Classification:** **P1 — High Risk (Production Deployment Gate)**
- **Impact:** In a public production deployment, `DEBUG=True` exposes detailed tracebacks and environment secrets upon exceptions. Lack of `SECURE_COOKIE` flags permits cookie transmission over insecure plaintext HTTP. `CORS_ALLOW_ALL_ORIGINS=True` allows arbitrary cross-origin script interactions.
- **Remediation Recommendation:** Enforce environment variable driven security toggles in production:
  `DEBUG = os.getenv('DJANGO_DEBUG', 'False').lower() == 'true'`
  `SESSION_COOKIE_SECURE = True`
  `CSRF_COOKIE_SECURE = True`
  `CORS_ALLOW_ALL_ORIGINS = False`

### [Finding SEC-03] Database Engine Configured as SQLite3
- **Location:** `khatapro/settings.py` (`DATABASES['default']['ENGINE'] = 'django.db.backends.sqlite3'`)
- **Evidence:** Captured database path `_appdata/Billentra/db.sqlite3`.
- **Classification:** **P2 — Medium Risk (Scalability & Concurrency)**
- **Impact:** SQLite locks the entire database file during writes. Under multi-tenant horizontal production load (multiple Gunicorn/uWSGI workers), high write concurrency will result in `database is locked` timeouts.
- **Remediation Recommendation:** Utilize PostgreSQL (`django.db.backends.postgresql`) for production deployments with connection pooling (e.g. PgBouncer), reserving SQLite exclusively for desktop standalone or offline local mode.

### [Finding SEC-04] Robust Defense-in-Depth Middleware Pipeline
- **Location:** `khatapro/settings.py` (21 active middleware layers)
- **Positive Findings:**
  - `RateLimitMiddleware` enforces anti-DDoS and brute-force throttling.
  - `RestrictAdminMiddleware` protects Django's `/admin/` from unauthorized access.
  - `SecurityHeadersMiddleware` injects modern browser defense headers (X-Frame-Options, X-Content-Type-Options).
  - `PageRuntimeEnforcementMiddleware` blocks unauthorized route execution.
  - `UniversalLocaleMiddleware` sanitizes malformed locale cookies against injection attacks.

---

## 3. Security Hardening Checklist for Production

| Control Point | Current State | Production Requirement | Status |
|---|---|---|---|
| `DEBUG` Mode | `True` | `False` | Must Change |
| SSL / HTTPS Redirection | `False` | `True` (behind Nginx/Reverse Proxy) | Must Change |
| Session & CSRF Cookies | `Secure=False` | `Secure=True`, `HttpOnly=True` | Must Change |
| CORS Origins | `AllowAll=True` | Whitelisted Domains | Must Change |
| API Default Permissions | `AllowAny` | `IsAuthenticated` | Must Change |
| Rate Limiting | Active (`RateLimitMiddleware`) | Verified active | PASS |
| Admin Path Protection | Active (`RestrictAdminMiddleware`)| Verified active | PASS |
| Locale Injection Filter | Active (`UniversalLocaleMiddleware`)| Verified active | PASS |

