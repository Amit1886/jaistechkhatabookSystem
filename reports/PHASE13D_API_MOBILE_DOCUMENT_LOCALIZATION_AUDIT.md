# PHASE 13D — API, MOBILE & DOCUMENT LOCALIZATION AUDIT
## INCREMENT 13D-1: FLUTTER, REST ENDPOINTS, PDF & MESSAGING SYSTEMS

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Scope:** Architectural Audit of REST APIs, Flutter Mobile App, ReportLab PDF, OpenPyXL, and WhatsApp Hub

---

## 1. REST API & HEADLESS LOCALIZATION

### Current State:
- Django REST Framework (DRF) installed and utilized for select authentication, dashboard, and offline billing endpoints.
- Endpoints return error strings, validation errors, and status messages predominantly in hardcoded English.

### Architectural Blueprint:
1. **Header-Based Language Activation:**
   - DRF requests will trigger `UniversalLocaleMiddleware` via `Accept-Language: <lang>`.
   - Alternatively, API tokens / JWT sessions will resolve the authenticated user's stored `user_language` preference.
2. **Standardized Localized Error Responses:**
   ```json
   {
       "status": "error",
       "code": "AUTHENTICATION_FAILED",
       "message": "अमान्य क्रेडेंशियल। कृपया पुनः प्रयास करें।",
       "localized": true,
       "lang": "hi"
   }
   ```
3. **Data Protection:** Machine-readable error codes (`AUTHENTICATION_FAILED`, `RECORD_NOT_FOUND`) remain permanent ASCII enums; only the human-readable `message` is translated.

---

## 2. FLUTTER MOBILE APP AUDIT (`flutter_offline_billing_app`)

### Current State:
- Located at [`flutter_offline_billing_app/`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/flutter_offline_billing_app/).
- `pubspec.yaml` includes `intl: ^0.19.0`.
- All screens, custom widgets, controllers, and dialogs currently use hardcoded English strings.
- No `.arb` localization files or `flutter_localizations` delegates configured.

### Proposed Architecture for Mobile:
1. **Intl & ARB Setup:**
   - Adopt Flutter's official synthetic localization package (`generate: true` in `pubspec.yaml`).
   - Create `lib/l10n/app_en.arb` and `lib/l10n/app_hi.arb`.
2. **Synchronization with Backend:**
   - On user login and sync, the Flutter app fetches the user's `user_language` preference from `/api/v1/user/profile/`.
   - The app updates its root `Locale(langCode)` dynamically using GetX / Provider state.
   - When offline, the app reads the cached locale from `flutter_secure_storage` or SQLite.

---

## 3. DOCUMENT GENERATION (PDF & EXCEL)

### Current State:
- **PDF (ReportLab / xhtml2pdf):** Hardcoded English titles, labels, and table headers in `reports/services/export_service.py` and `scheduled_delivery_service.py`.
- **Excel (OpenPyXL):** Hardcoded English header lists in export routines.

### Proposed Architecture for Documents:
1. **Active Translation in Document Renderers:**
   - Wrap document titles and headers with standard gettext:
     ```python
     from django.utils.translation import gettext as _
     ws["A1"] = _("BILLENTRA ERP — FINANCIAL RECONCILIATION STATEMENT")
     ```
2. **Font Support for Non-Latin Scripts:**
   - Standard PDF Type1 fonts (Helvetica, Times) cannot render Devanagari (Hindi, Marathi), Bengali, Tamil, or Arabic scripts (causing `UnicodeEncodeError` or empty boxes).
   - **Mandatory Prerequisite:** Register Unicode TrueType fonts (e.g. `NotoSansDevanagari.ttf`, `NotoSansArabic.ttf`, or Google `Noto Sans` variable font) with ReportLab's `pdfmetrics.registerFont()`.

---

## 4. AUTOMATED NOTIFICATIONS (EMAIL & WHATSAPP)

### Current State:
- Email subject and body strings in scheduled delivery use English text templates.
- WhatsApp Hub messages send English formatted summaries.

### Proposed Architecture for Notifications:
1. **Recipient-Centric Language Resolution:**
   - For internal executive deliveries: Render in the schedule owner's preferred language.
   - For customer receipts and payment reminders: Render in the party's stored language preference (or tenant default if unset).
2. **Multi-Language WhatsApp Templates:**
   - Meta Cloud API requires pre-approved template namespaces for each supported language code (e.g. `reconciliation_summary_hi`, `reconciliation_summary_en`).
   - Web Gateway Adapter can dispatch arbitrary UTF-8 encoded text directly.

