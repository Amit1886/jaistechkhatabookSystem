# PHASE 13D-2 — API CONTRACT REPORT
## MULTILINGUAL & LOCALIZATION API SPECIFICATION

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-2  
**Scope:** REST / JSON Endpoints for Client Language Configuration, Preference Persistence, and Catalog Health

---

## 1. OVERVIEW & ENDPOINT REGISTRATION

Phase 13D-2 delivers a standardized, headless-compatible API contract enabling Web Portals, POS Terminals, Self-Checkout Kiosks, and the Flutter Mobile Application to interact with the centralized language engine.

Registered in [`core_settings/urls.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core_settings/urls.py) and implemented in [`core_settings/locale_api_views.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core_settings/locale_api_views.py):
1. `GET  /settings/api/locale/config/`
2. `POST /settings/api/locale/preference/`
3. `GET  /settings/api/locale/catalogs/health/`

---

## 2. API SPECIFICATIONS

### A. GET `/settings/api/locale/config/`
Retrieves the complete active language configuration, supported languages list, text direction, and fallback defaults for the requesting client.

**Headers:**
- `Accept-Language` (Optional): Browser or mobile locale negotiation.

**Response (HTTP 200 OK):**
```json
{
  "status": "success",
  "data": {
    "current_language": "en",
    "direction": "ltr",
    "fallback_language": "en",
    "supported_languages": [
      {
        "code": "en",
        "name": "English",
        "native_name": "English",
        "direction": "ltr",
        "locale_code": "en_US",
        "is_active": true
      },
      {
        "code": "hi",
        "name": "Hindi",
        "native_name": "हिन्दी",
        "direction": "ltr",
        "locale_code": "hi_IN",
        "is_active": false
      }
    ],
    "tenant_default_language": "en",
    "user_preference": null
  }
}
```

---

### B. POST `/settings/api/locale/preference/`
Sets the client's language preference. If the user is authenticated, persists the preference permanently into `SettingValue` (`user_language`). Sets the standard `django_language` session and response cookie for immediate browser synchronization.

**Request Payload:**
```json
{
  "language": "hi"
}
```

**Success Response (HTTP 200 OK):**
```json
{
  "status": "success",
  "message": "Language preference set to 'hi'.",
  "current_language": "hi",
  "persisted_user": true
}
```
*Response Headers:* `Set-Cookie: django_language=hi; Max-Age=31536000; Path=/; SameSite=Lax`

**Error Response - Disabled or Unsupported Code (HTTP 400 Bad Request):**
```json
{
  "status": "error",
  "message": "Language 'ar' is unsupported or disabled."
}
```

---

### C. GET `/settings/api/locale/catalogs/health/`
Provides read-only administrative inspection of translation catalog PO/MO health, compilation states, and translation coverage metrics across all registered languages.

**Response (HTTP 200 OK):**
```json
{
  "status": "success",
  "catalogs": [
    {
      "language_code": "en",
      "name": "English",
      "enabled": true,
      "direction": "ltr",
      "po_file_exists": true,
      "mo_file_exists": true,
      "total_strings": 1,
      "translated_strings": 1,
      "untranslated_strings": 0,
      "is_compiled": true,
      "approval_status": "approved",
      "fallback_language": "en"
    },
    {
      "language_code": "hi",
      "name": "Hindi",
      "enabled": true,
      "direction": "ltr",
      "po_file_exists": true,
      "mo_file_exists": true,
      "total_strings": 178,
      "translated_strings": 177,
      "untranslated_strings": 1,
      "is_compiled": true,
      "approval_status": "approved",
      "fallback_language": "en"
    }
  ]
}
```

---

## 3. VERIFICATION EVIDENCE

Test execution results from `scripts/test_phase13d2_language_engine.py`:
```text
[TEST 6] Multilingual REST API Endpoints:
  GET /settings/api/locale/config/ -> HTTP 200 (Current: en)
  POST /settings/api/locale/preference/ (valid 'hi') -> HTTP 200, Persisted & Cookie Set [PASS]
  POST /settings/api/locale/preference/ (disabled 'ar') -> HTTP 400 Rejected [PASS]
  GET /settings/api/locale/catalogs/health/ -> HTTP 200 [PASS]
```

**Status:** **PASSED & VERIFIED**

