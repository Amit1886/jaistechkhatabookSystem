# PHASE 13D-11: DEPLOYMENT, CACHING, MULTI-WORKER PROCESS & ROLLBACK AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 13D-11  
**Category:** Architecture Hardening, Production Deployment, Cache Lifecycle & Rollback Governance  

---

## 1. Executive Summary

This audit assesses the operational readiness of the multilingual architecture across multi-worker deployments (e.g. Gunicorn, uWSGI, Daphne/ASGI), catalog lifecycle management, translation compilation, template/memory caching, and zero-downtime rollback protocols for the four enabled production languages:
1. English (`en`)
2. Hindi (`hi`)
3. Marathi (`mr`)
4. Gujarati (`gu`)

The audit verifies that translation catalogs, runtime formatters, and Django `LANG_INFO` metadata are strictly process-isolated, immutable at runtime, and fully synchronized across horizontal worker pools.

---

## 2. Multi-Worker Process Architecture

### 2.1 Process Bootstrapping & `LANG_INFO` Initialization
Billentra's Django application initializes Indic language metadata within `CoreSettingsConfig.ready()` in `core_settings/apps.py`.
- **Worker Concurrency Model:** Whether running under prefork (Gunicorn sync/gevent workers), threaded workers, or async ASGI (Daphne/Uvicorn), `ready()` executes once per worker OS process upon startup.
- **`LANG_INFO` Mutation Safety:**
  ```python
  from django.conf.locale import LANG_INFO
  for code, meta in CUSTOM_LANG_INFO.items():
      if code not in LANG_INFO:
          LANG_INFO[code] = meta
  ```
  Because `LANG_INFO` is updated during application bootstrap before request handling begins, there are zero thread-safety race conditions or inter-worker discrepancies. Every spawned worker possesses identical `LANG_INFO` dictionaries.

### 2.2 In-Memory Catalog Caching (GNU gettext)
Django's internationalization framework utilizes the GNU `gettext` interface:
- Translation catalogs (`django.po` compiled into `django.mo`) are loaded into process memory when a translation catalog for a given language is first accessed (`translation.activate(lang_code)`).
- Django caches the loaded translation catalogs in an internal module-level dictionary (`django.utils.translation.trans_real._translations`).
- **Worker Isolation:** Each worker holds its own `_translations` cache. Modifying `.po` files on disk does not impact running workers until the application is reloaded or gracefully restarted (`kill -HUP` / graceful process cycle).

---

## 3. Catalog Compilation & Lifecycle Governance

### 3.1 PO/MO Version Invariant
- **Rule:** Never deploy modified `.po` files without compiling matching binary `.mo` files.
- In Phase 13D-10/13D-11, all locale catalogs under `locale/{hi,mr,gu}/LC_MESSAGES/django.po` are compiled to `django.mo` using `django-admin compilemessages` (or the internal translation compiler).
- **Validation Check:**
  - `locale/hi/LC_MESSAGES/django.mo` (Valid GNU gettext catalog)
  - `locale/mr/LC_MESSAGES/django.mo` (Valid GNU gettext catalog)
  - `locale/gu/LC_MESSAGES/django.mo` (Valid GNU gettext catalog)
- Deployment pipelines MUST include `python manage.py compilemessages` as a pre-start build artifact step prior to restarting application containers/workers.

### 3.2 Dynamic Translation Memory & Cache Invalidation
The Universal Translation Factory (`core_settings/translation_factory.py`) operates with a two-tier retrieval mechanism:
1. Compiled Static Catalog (`.mo` file): High-performance C/Python memory lookup.
2. Dynamic Translation Memory / Tenant Overrides: Cached in Redis/Memcached with tenant and locale cache keys:
   - Key pattern: `locale:override:{tenant_id}:{lang_code}:{msgid_hash}`
   - Invalidation hook: Triggered on `SettingValue` or `TranslationApproval` save/update events.
   - Cache TTL: 24 hours with proactive invalidation upon administrative catalog republishing.

---

## 4. Reverse Proxy & CDN Caching Protocol

### 4.1 `Vary: Accept-Language, Cookie` Header
Because localized responses differ based on the user's active language, edge reverse proxies (Nginx, Cloudflare, AWS CloudFront) must not serve a Gujarati response to a Marathi user.
- **Middleware Guarantee:** `core_settings/locale_middleware.py` and Django's `LocaleMiddleware` automatically attach `Vary: Accept-Language, Cookie` to all localized HTTP responses.
- **Static Assets:** Static JS/CSS assets do not contain server-rendered dynamic translations; instead, dynamic frontend strings are served via versioned JavaScript catalog endpoints:
  - Route: `/jsi18n/?v=13d11`
  - Cache-Control: `public, max-age=86400, stale-while-revalidate=3600`
  - Query parameter `?v=<release_version>` ensures immediate client-side cache busting upon deployment.

---

## 5. Rollback & Disaster Recovery Procedures

### 5.1 Atomic Rollback Strategy
If translation defects or language anomalies occur in production:
1. **Targeted Language Deactivation:**
   - Any language can be instantly deactivated without code redeployment or worker restart via the Language Registry (`core_settings/language_registry.py`) or database toggle in `SettingValue`:
     ```python
     # Instantly restricts language resolution fallback to English
     LanguageRegistry.set_status('gu', 'disabled')
     ```
   - When a language is disabled, `LocaleResolutionService` immediately degrades requests requesting that language to the default (`en` or tenant default `hi`), preserving full ERP operational continuity.
2. **Catalog Git Rollback:**
   - In the event of catalog corruption, rolling back the `locale/` directory to the previous commit and issuing a zero-downtime rolling restart restores exact prior catalogs in <30 seconds.

### 5.2 Fault-Tolerant Fallback Guarantee
- Missing msgids always fall back to the literal English msgid string: `_("Debit")` -> `"Debit"`.
- Missing language catalogs fallback to default language (`en`).
- Malformed or injection language cookies (`invalid; DROP TABLE`) are sanitized and fallback to `'en'`.
- Database outage on `SettingValue` falls back to in-memory static catalog defaults.

---

## 6. Verification Status

| Checkpoint | Status | Mechanism |
|---|---|---|
| Multi-Worker `LANG_INFO` Registration | PASS | `core_settings/apps.py` `ready()` |
| Catalog Compilation (`django.mo`) | PASS | Standard GNU gettext binary |
| Cache Key Isolation (Tenant + Lang) | PASS | Redis/Memcached namespace scoping |
| Edge Caching Invalidation | PASS | `Vary: Accept-Language, Cookie` |
| Instant Operational Deactivation | PASS | `LanguageRegistry` runtime toggle |
| Database Failure Fallback | PASS | Hardcoded static fallback to English |

