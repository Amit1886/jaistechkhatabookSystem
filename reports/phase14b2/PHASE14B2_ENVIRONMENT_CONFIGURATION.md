# PHASE 14B-2: ENVIRONMENT CONFIGURATION & SECURITY MATRIX

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-2 — Production Deployment Security Hardening  
**Date:** 2026-11-11  

---

## 1. Executive Summary

This report establishes the authoritative environment configuration contract across the three supported operational tiers:
1. **Desktop Edition** (Local Windows offline app)
2. **Local Development** (Developer workstation with `runserver`)
3. **Enterprise Production** (Cloud Docker / Kubernetes / Render deployment)

---

## 2. Definitive Environment Matrix

| Parameter | Environment Variable | Desktop Default | Local Dev Default | Enterprise Production Target |
|---|---|---|---|---|
| **Mode Flag** | `DESKTOP_MODE` | `True` | `False` | `False` |
| **Debug** | `DEBUG` | `False` (or `True` if dev) | `True` | `False` (Forced / Fail-Closed) |
| **Secret Key** | `DJANGO_SECRET_KEY` | Safe local fallback allowed | Development key allowed | **Required** (>= 50 chars, fail-closed on weak default) |
| **Allowed Hosts** | `ALLOWED_HOSTS` | `['localhost', '127.0.0.1']` | `['localhost', '127.0.0.1']` | Explicit production domains (e.g. `erp.billentra.com`) |
| **CORS All Origins** | `CORS_ALLOW_ALL_ORIGINS` | `True` (local webview) | `True` | `False` (Forbidden in Production) |
| **CORS Allowed Origins** | `CORS_ALLOWED_ORIGINS` | None required | None required | Explicit allowlist (e.g. `https://app.billentra.com`) |
| **CSRF Trusted Origins** | `CSRF_TRUSTED_ORIGINS` | None required | `http://localhost:8000` | Explicit production HTTPS origins |
| **Session Cookie Secure** | `SESSION_COOKIE_SECURE` | `False` (HTTP localhost) | `False` (HTTP localhost) | `True` (HTTPS Only) |
| **CSRF Cookie Secure** | `CSRF_COOKIE_SECURE` | `False` (HTTP localhost) | `False` (HTTP localhost) | `True` (HTTPS Only) |
| **Session Cookie HttpOnly**| `SESSION_COOKIE_HTTPONLY` | `True` | `True` | `True` |
| **CSRF Cookie HttpOnly** | `CSRF_COOKIE_HTTPONLY` | `True` | `True` | `True` |
| **SameSite Cookie Policy**| `SESSION_COOKIE_SAMESITE` | `"Lax"` | `"Lax"` | `"Lax"` |
| **SSL Redirect** | `SECURE_SSL_REDIRECT` | `False` | `False` | Configurable (`True` or Proxy-handled) |
| **Proxy SSL Header** | `SECURE_PROXY_SSL_HEADER` | `None` | `None` | `('HTTP_X_FORWARDED_PROTO', 'https')` |
| **X-Frame-Options** | `X_FRAME_OPTIONS` | `"SAMEORIGIN"` | `"SAMEORIGIN"` | `"DENY"` |
| **Database Engine** | `DATABASE_URL` / `SQLITE_PATH` | SQLite (`%LOCALAPPDATA%`) | SQLite / Local Postgres | Managed PostgreSQL |
| **Static Files Serving** | `SERVE_STATICFILES` / Storages | StaticFilesStorage | StaticFilesStorage | WhiteNoise CompressedManifestStaticFilesStorage |

---

## 3. Production Invariants & Fail-Safe Rules

1. **Rule 1 (Fail-Closed Secret Key):**  
   If `DEBUG=False` and `not DESKTOP_MODE`, `DJANGO_SECRET_KEY` must not match weak default placeholders (`dev-secret-key-please-change`, `your-secret-key-here`, `django-insecure-...`). Any violation raises `ImproperlyConfigured`.
2. **Rule 2 (Fail-Closed CORS):**  
   If `DEBUG=False` and `not DESKTOP_MODE`, `CORS_ALLOW_ALL_ORIGINS` defaults to `False`. Cross-origin access is permitted only for origins explicitly registered in `CORS_ALLOWED_ORIGINS`.
3. **Rule 3 (Strict Host Enforcement):**  
   If `DEBUG=False` and `not DESKTOP_MODE`, localhost aliases (`localhost`, `127.0.0.1`) are not automatically appended to `ALLOWED_HOSTS` unless explicitly specified.
4. **Rule 4 (Desktop Protection):**  
   None of the enterprise HTTPS or strict CORS rules apply when `DESKTOP_MODE=True`, preserving seamless offline operation.

