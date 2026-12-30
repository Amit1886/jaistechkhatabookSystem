# PHASE 14B-2: CORS, CSRF & HTTPS AUDIT REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-2 — Production Deployment Security Hardening  
**Target:** Web Application Security Layers  
**Date:** 2026-11-11  

---

## 1. Executive Summary

This report evaluates cross-origin resource sharing (CORS), cross-site request forgery (CSRF), and HTTPS/transport layer security policies configured for enterprise production.

---

## 2. CORS Policy Evaluation

### Historical State
Prior to Phase 14B-2, `CORS_ALLOW_ALL_ORIGINS = True` was hardcoded globally. Any external malicious website could attempt cross-origin requests against the ERP APIs with credentials enabled.

### Hardened State
- In Enterprise Production (`DEBUG=False` and `DESKTOP_MODE=False`):
  - `CORS_ALLOW_ALL_ORIGINS` defaults to `False`.
  - `CORS_ALLOWED_ORIGINS` is populated from the comma-separated `CORS_ALLOWED_ORIGINS` environment variable.
  - Cross-origin API calls from unauthorized third-party web domains are rejected by `CorsMiddleware`.

---

## 3. CSRF Protection Architecture

- **CsrfViewMiddleware**: Active in the core middleware pipeline.
- **CSRF Cookie Security**:
  - In production (`not DEBUG and not DESKTOP_MODE`): `CSRF_COOKIE_SECURE = True`.
  - In desktop / local dev: `CSRF_COOKIE_SECURE = False`.
  - HttpOnly flag: `CSRF_COOKIE_HTTPONLY = True`.
  - SameSite policy: `CSRF_COOKIE_SAMESITE = "Lax"`.
- **CSRF Trusted Origins**:
  - Sourced from `CSRF_TRUSTED_ORIGINS` environment variable.
  - Ensures POST requests from trusted reverse-proxy HTTPS domains succeed without triggering 403 CSRF verification failures.

---

## 4. HTTPS & Reverse Proxy Handling

- **SSL Termination Awareness**:
  - `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`
  - Allows Django to correctly identify HTTPS connections behind standard cloud load balancers (e.g. AWS ALB, Render, Nginx, Cloudflare) without entering redirect loops.
- **SSL Redirect & HSTS**:
  - Configurable via `SECURE_SSL_REDIRECT=True`.
  - When enabled in production, activates:
    - `SECURE_HSTS_SECONDS = 31536000` (1 year)
    - `SECURE_HSTS_INCLUDE_SUBDOMAINS = True`
    - `SECURE_HSTS_PRELOAD = True`

