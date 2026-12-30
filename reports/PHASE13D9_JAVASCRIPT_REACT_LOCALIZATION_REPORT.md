# PHASE 13D-9 — JAVASCRIPT & REACT LOCALIZATION ARCHITECTURE

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 13D-9 Frontend Gap Closure  

---

## 1. Client-Side Localization Architecture Audit

Billentra's frontend is primarily server-rendered via Django templates, with dynamic client-side interactions handled via lightweight vanilla JavaScript and Bootstrap components.

### Dynamic Localization Mechanisms:
1. **Django JavaScriptCatalog (`/jsi18n/`):**
   - Exposed in `khatapro/urls.py` via `django.views.i18n.JavaScriptCatalog.as_view()`.
   - Provides runtime access to `django.gettext`, `django.ngettext`, and `django.interpolate` within client scripts.
   - Automatically synchronizes with the active session locale resolved by `UniversalLocaleMiddleware`.

2. **Universal Permission Runtime (`static/js/universal_permission_runtime.js`):**
   - Reads localized labels for action modals, button states, and toast notifications.
   - Automatically detects the document language via `document.documentElement.lang`.

3. **Global Page Header Script (`static/js/global_page_header.js`):**
   - Manages topbar tooltips, search filters, and language dropdown auto-submission.

---

## 2. Frontend State Synchronization
- When the language selector dropdown triggers `form.submit()`, it posts to `set_language`.
- Django sets the `django_language` cookie and persists the setting in the user session.
- On page reload:
  - `<html lang="{{ LANGUAGE_CODE }}" dir="{{ LANGUAGE_BIDI|yesno:'rtl,ltr' }}">` sets the DOM locale.
  - `/jsi18n/` serves JavaScript catalogs localized to the chosen language.
  - No client-side translation caching drift occurs.

