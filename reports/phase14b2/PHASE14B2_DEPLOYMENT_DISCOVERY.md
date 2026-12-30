# PHASE 14B-2: PRODUCTION DEPLOYMENT SECURITY DISCOVERY REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-2 — Production Deployment Security Hardening  
**Target:** `khatapro/settings.py` and Runtime Environments  
**Date:** 2026-11-11  

---

## 1. Executive Summary

As part of Phase 14B-2 addressing **`RISK-02` (Production Security Configuration)**, this discovery report analyzes the current settings architecture, environment variable loading mechanisms, runtime deployment mode bifurcations, and security settings in `khatapro/settings.py`.

The system supports two foundational operating paradigms:
1. **Desktop Edition**: Windows offline application, standalone SQLite database (`%LOCALAPPDATA%/Billentra/db.sqlite3`), signed-cookies session engine, desktop CSRF bypass middleware, local HTTP execution without forced SSL.
2. **Enterprise Cloud Edition**: Cloud server / Docker / Render deployment, PostgreSQL backend via `DATABASE_URL`, strict HTTPS, `DEBUG=False`, production cookie flags, explicit domain controls.

---

## 2. Inventory of Current Settings & Vulnerabilities

| Setting Parameter | Current Default Value | Current Source / Condition | Risk Analysis / Gap Identified |
|---|---|---|---|
| `DEBUG` | Evaluates to `True` if set in `.env`, or default fallback to `False` in code | `os.getenv("DEBUG", "False")` | In `.env`, `DEBUG=True` is actively set. If pushed to cloud without overriding `.env`, debug screens, traceback exposure, and leakages occur. |
| `SECRET_KEY` | `os.getenv("DJANGO_SECRET_KEY") or "dev-secret-key-please-change"` | `.env` has `DJANGO_SECRET_KEY=your-secret-key-here` | Weak, short (<50 chars), predictable key fallback. In production (`DEBUG=False`), an insecure default must trigger an `ImproperlyConfigured` fatal exception. |
| `ALLOWED_HOSTS` | `['jaistechkhatabooksystem-nken.onrender.com']` + automatic `['localhost', '127.0.0.1', '127.0.0.2', 'testserver']` | Hardcoded `if (DEBUG or RUNNING_RUNSERVER or True)` appends localhost | In production, arbitrary localhosts should not be blindly appended unless in Desktop or Dev mode. Production hosts must be explicitly validated. |
| `CORS_ALLOW_ALL_ORIGINS` | `True` (hardcoded unconditionally on line 615) | Explicit setting | **CRITICAL RISK**: In production, `CORS_ALLOW_ALL_ORIGINS=True` allows any external domain to execute cross-origin authenticated requests if credentials are enabled. Must be restricted in production. |
| `CORS_ALLOWED_ORIGINS` | Not configured | None | Must support comma-separated whitelist from `CORS_ALLOWED_ORIGINS` environment variable. |
| `CSRF_TRUSTED_ORIGINS` | `['https://jaistechkhatabooksystem-nken.onrender.com']` | `os.getenv("CSRF_TRUSTED_ORIGINS", ...)` | Needs configurable multi-origin support matching production domains. |
| `SESSION_COOKIE_SECURE` | Hardcoded `False` on line 678; conditional in line 875 | Overwritten conditionally only `if not DEBUG and not DESKTOP_MODE` | In production HTTPS, must default to `True` unless explicitly opted-out. |
| `CSRF_COOKIE_SECURE` | Hardcoded `False` on line 679; conditional in line 876 | Overwritten conditionally only `if not DEBUG and not DESKTOP_MODE` | In production HTTPS, must default to `True`. |
| `SECURE_SSL_REDIRECT` | Hardcoded `False` on line 687; conditional in line 877 | `os.getenv("SECURE_SSL_REDIRECT", "False")` | Must remain `False` in Desktop/Local dev, but support reverse-proxy HTTPS awareness without infinite redirect loops. |
| `SECURE_PROXY_SSL_HEADER`| `("HTTP_X_FORWARDED_PROTO", "https")` | Explicit on line 673 | Configured properly for trusted reverse proxies (e.g. Render, Nginx, AWS ALB). |
| `X_FRAME_OPTIONS` | `"SAMEORIGIN"` (line 691) / `"DENY"` (line 874) | Mixed | In production, clickjacking protection is active. |

---

## 3. Desktop Mode vs Enterprise Mode Dependencies

### Desktop Mode Guarantees
- `DESKTOP_MODE = IS_FROZEN or (os.getenv("DESKTOP_MODE", "False").strip().lower() in {"1", "true", "yes", "on"})`
- `DATABASES['default']` resolves to local SQLite path (`%LOCALAPPDATA%/Billentra/db.sqlite3`).
- `SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"`
- `SESSION_COOKIE_SECURE = False`, `CSRF_COOKIE_SECURE = False` (required for `http://127.0.0.1:<port>`).
- No Daphne / Channels redis requirement (`CHANNEL_LAYERS = {}`).
- No Whitenoise compression requirement; uses direct `StaticFilesStorage`.

### Enterprise Cloud Mode Guarantees
- `DEBUG = False`.
- `DJANGO_SECRET_KEY` must be set and cannot be the default insecure key.
- `DATABASE_URL` provides managed PostgreSQL connection pooling (`conn_max_age=600`).
- `CORS_ALLOW_ALL_ORIGINS = False`; origins strictly matched against `CORS_ALLOWED_ORIGINS`.
- `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`.
- `WHITENOISE` provides gzip/brotli compressed manifest static file serving.

---

## 4. Discovery Conclusion

The settings require structured hardening in `khatapro/settings.py` so that:
1. When `DEBUG=False` and `not DESKTOP_MODE`, insecure defaults fail closed.
2. When in `DESKTOP_MODE` or `DEBUG=True`, offline and developer ergonomics remain 100% operational.
3. No broad rewrite or duplicate settings module is introduced.

