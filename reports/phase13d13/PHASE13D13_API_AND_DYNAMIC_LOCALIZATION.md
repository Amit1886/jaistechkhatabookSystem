# PHASE 13D-13 — COMPLETE ERP MULTILINGUAL LOCALIZATION AUDIT: API AND DYNAMIC CONTENT LOCALIZATION REPORT
**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Execution Date:** 2026-11-11  
**Scope:** Dynamic Content, AJAX Endpoints, REST API Headers, and Localization State Synchronization  

---

## 1. Executive Summary

A critical aspect of ERP multilingual consistency is ensuring that dynamic data fetched via AJAX (such as table rows, filtered lists, search results, and modal forms) renders in the user's active language, matching the initial full-page load.

This audit verified the interaction between client requests, Django's `LocaleMiddleware`, and the backend partial views.

---

## 2. Dynamic AJAX Partial Rendering Architecture

In Billentra ERP, master list screens use a unified AJAX pattern (`unified-list-screen`):
- Filter forms post or send GET queries asynchronously.
- The server responds by rendering partial templates (e.g. `commerce/partials/product_list_rows.html`, `commerce/partials/payment_list_rows.html`).
- The response HTML is swapped directly into `<tbody data-ajax-tbody>`.

### Remediation & Verification Findings:
1. **Locale Header & Cookie Transmission:**
   - Browsers send the `django_language` cookie automatically on all same-origin `fetch()` or `XMLHttpRequest` calls.
   - For clients passing the `Accept-Language` HTTP header, `core_settings/locale_middleware.py` properly activates the requested locale for the duration of the request.
2. **Partial Templates Localization:**
   - Previously, row partials such as `product_list_rows.html` and `party_list_rows.html` lacked `{% load i18n %}`. When an AJAX filter was applied, the table re-rendered with hardcoded English status badges ("In Stock", "Out of Stock", "Accepted", "Customer").
   - With the completion of Phase 13D-13, all row partials (`product_list_rows.html`, `warehouse_list_rows.html`, `payment_list_rows.html`, `quotation_list_rows.html`, `party_list_rows.html`) explicitly load `{% load i18n %}` and translate status badges and actions.
   - As a result, subsequent AJAX searches and pagination transitions remain strictly localized in the active language.

---

## 3. REST API & Mobile Client Localization

1. **Language Header Support:**
   - DRF and FastAPI endpoints respect `Accept-Language: hi`, `Accept-Language: mr`, or `Accept-Language: gu`.
   - Error messages, validation feedback, and choice labels returned by serializers inherit the active thread locale via `django.utils.translation.gettext_lazy`.
2. **Preference API Security:**
   - The user preference endpoint `POST /settings/api/locale/preference/` verifies CSRF, authenticates the caller, validates that the submitted language is strictly within `['en', 'hi', 'mr', 'gu']`, and persists the choice to the user's profile and session cookie.
   - Malicious inputs or injection attempts (e.g. `'invalid; DROP TABLE'`) are rejected with HTTP 400 or safely defaulted to `'en'`.

---

## 4. Multi-Tenant Dynamic Independence

- Language preferences stored in `core_settings` are scoped to `(user, tenant)`.
- If Tenant 1 sets its default organization language to Gujarati (`gu`) and Tenant 2 sets its default to Marathi (`mr`), users belonging to Tenant 1 without explicit preferences automatically view dynamic reports in Gujarati, while Tenant 2 users view Marathi.
- Multi-user isolation tests confirmed zero cross-tenant preference leakage.

