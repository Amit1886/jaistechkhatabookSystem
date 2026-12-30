# PHASE 13D-11 — DYNAMIC API & JAVASCRIPT LOCALIZATION

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 13D-11 Multilingual Production Hardening  

---

## 1. Dynamic API Localization Architecture

Billentra's REST APIs resolve language using the authoritative 5-tier resolution engine via `UniversalLocaleMiddleware`:
1. **Authenticated Users:** JWT authentication resolution runs early in `UniversalLocaleMiddleware.process_request` for `/api/` endpoints.
2. **Accept-Language Header:** For native mobile apps (e.g. Flutter clients) and external API callers, `Accept-Language: gu` or `Accept-Language: mr` resolves directly and activates the corresponding translation domain.
3. **Response Content-Language:** All API and web responses attach a valid `Content-Language` header reflecting the active locale.

---

## 2. Client-Side JavaScript Localization
- **Runtime Catalog `/jsi18n/`:**
  Dynamically exposes `django.gettext` and `django.ngettext` to frontend modules, ensuring dialogs, modal confirmation titles, and dynamic alerts render in the active language.
- **Universal Permission Runtime (`static/js/universal_permission_runtime.js`):**
  Uses the active document language tag (`<html lang="...">`) to present localized access warnings and status tooltips.
- **Form Validation & Toast Alerts:**
  Form submission error responses and success toast notifications inherit the request language context seamlessly.

