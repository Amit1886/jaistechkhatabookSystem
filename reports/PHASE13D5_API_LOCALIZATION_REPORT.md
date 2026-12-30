# PHASE 13D-5: UNIVERSAL REST API LOCALIZATION REPORT

## Executive Summary
Phase 13D-5 integrates the existing centralized localization architecture directly into Django REST Framework (DRF) APIs and client communication pipelines across Billentra ERP (`phase2-design-production`).

---

## 1. Request Language Negotiation Pipeline
API requests automatically resolve their response language through the centralized 5-tier preference resolution engine (`core_settings/locale_service.py`):
1. **Authenticated User Setting:** `SettingValue` (`user_language`).
2. **Tenant Default Language:** `Tenant.metadata['default_language']`.
3. **Session / Cookie State:** `django_language`.
4. **HTTP Header Negotiation:** `Accept-Language` (e.g. `hi-IN,hi;q=0.9,en;q=0.8`).
5. **System Fallback:** `en` (English).

### Early JWT Authentication Support:
The `UniversalLocaleMiddleware` was enhanced to inspect Bearer tokens early in the middleware chain for `/api/` and `/settings/api/` endpoints, allowing authenticated user language preferences to be resolved before views execute.

---

## 2. Localized Exception & Validation Handling
- **Module:** `core_settings/drf_localization.py`
- **Settings Hook:** `REST_FRAMEWORK['EXCEPTION_HANDLER'] = "core_settings.drf_localization.localized_exception_handler"`
- **Capabilities:**
  - Automatically translates standard DRF error strings (`detail`, `message`, field validation errors) using Django's translation catalog.
  - Injects `Content-Language` response header matching the active language.
  - HTTP 401, 403, 404, and 400 error payloads preserve strict JSON schemas without breaking client parsers.

---

## 3. Data Integrity & Isolation Guardrails
- **Database Keys Unchanged:** Business keys, UUIDs, voucher codes, GSTINs, and model primary keys are never translated.
- **Tenant Isolation:** Cross-tenant settings leaks are strictly prevented; tenant-specific preferences remain bound to authenticated tenant context.
- **Disabled Languages Blocked:** Unapproved languages (such as Arabic `ar`) automatically fall back to `en` in production APIs.

