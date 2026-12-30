# JaisTech ERP — Universal Multilingual & India Localization Architecture Report
**Phase 1 & Phase 2 Architecture Specification & Existing Coverage Audit**

**Date:** November 7, 2026  
**Repository:** `jaistechkhatabookSystem`  
**Active Branch:** `phase2-design-production`  
**Product:** JaisTech ERP / Billentra  
**Auditor:** Senior Django ERP Architect & Localization Integration Lead  
**Mode:** ARCHITECTURE AUDIT & SPECIFICATION (Strictly Read-Only / Zero Code Alterations)

---

## 1. Executive Summary

This architecture report establishes the foundation for building JaisTech ERP's **Universal Multilingual & India Localization System**, covering English, Hindi, and the 21 regional Eighth Schedule Indian languages (Assamese, Bengali, Bodo, Dogri, Gujarati, Kannada, Kashmiri, Konkani, Maithili, Malayalam, Manipuri/Meitei, Marathi, Nepali, Odia, Punjabi, Sanskrit, Sindhi, Tamil, Telugu, Urdu, and Santali).

### Key Audit Findings
1. **Current Localization Coverage:** **< 2%**
   - Django settings define `LANGUAGE_CODE = "en-us"` and `USE_I18N = True`, but `django.middleware.locale.LocaleMiddleware` is **missing** from `MIDDLEWARE`.
   - Only 3 third-party/admin templates currently load `{% load i18n %}` (`templates/admin/base_site.html`, `socialaccount/base_entrance.html`, `socialaccount/login.html`).
   - Core ERP templates (`base_ui.html`, `sidebar.html`, `pc_universal.html`, POS, Billing, Invoices) contain hardcoded English strings.
   - Flutter application (`flutter_offline_billing_app/pubspec.yaml`) includes `intl: ^0.19.0`, but lacks `.arb` localization files or `flutter_localizations` delegates.
   - React components and FastAPI lack language preference middleware and translation bundles.
2. **PDF & Invoice Rendering:**
   - Invoices and print documents are rendered via `accounts.utils.render_to_pdf_bytes()` using `xhtml2pdf` (`pisa`).
   - Missing UTF-8 Indian script font declarations cause unrendered boxes (Mojibake/tofu) for Indic scripts in PDF generators. TrueType Unicode fonts (Noto Sans / Noto Serif Devanagari, Bengali, Tamil, etc.) must be registered with `@font-face`.
3. **Financial & Data Isolation Principle:**
   - Database internal values, SKU codes, ledger entries, GST numbers, payment IDs, and mathematical calculations will **never** be translated.
   - Only user-facing display strings, navigation menus, badges, tooltips, validation errors, and document headers will be localized.

---

## 2. Existing Architecture Audit & Coverage Inventory

| Layer / Subsystem | Location | Current i18n Mechanism | Language Coverage | Gaps Identified |
| :--- | :--- | :--- | :--- | :--- |
| **Django Core / Settings** | `khatapro/settings.py` | `USE_I18N = True` | en-us only | Missing `LocaleMiddleware`, missing `LANGUAGES` tuple, missing `LOCALE_PATHS`. |
| **Top Navigation & Headers** | `templates/core/base_ui.html` | Hardcoded English | 0% | Topbar, user dropdown, branch selector, and title tags are hardcoded English. |
| **Shared Navigation Sidebar** | `templates/core/sidebar.html` | Hardcoded English | 0% | All 25+ module menu labels (POS, Billing, Inventory, CRM, etc.) are un-translated. |
| **Universal Screen Wrapper** | `templates/core/pc_universal.html` | Hardcoded English | 0% | Header card titles, action buttons, and badges have no translation tags. |
| **POS & Quick Billing** | `pos/templates/`, `commerce/templates/` | Hardcoded English | 0% | Product search, cart summaries, tax labels, and payment method buttons are English only. |
| **Customer Portal & Links** | `portal/templates/portal/` | Hardcoded English | 0% | Customer-facing payment links, invoice detail, and order status are English only. |
| **PDF Invoice Generation** | `commerce/templates/commerce/invoice_print.html` | Hardcoded English + `xhtml2pdf` | 0% | Missing Indic Unicode font embedding; table headers and totals hardcoded in English. |
| **FastAPI Super App** | `fastapi_app/routers/` | None | 0% | JSON responses return hardcoded English error and receipt strings. |
| **Flutter Mobile App** | `flutter_offline_billing_app/` | Dependency `intl` present in `pubspec.yaml` | 0% | No localized strings, no locale state management in Dart files. |
| **User & Tenant Preferences**| `accounts.User`, `Tenant`, `UISettings` | None | 0% | No `preferred_language` field on User or Tenant models. |

---

## 3. Initial Language Coverage (23 Indian Languages)

| # | Language Name (English) | Native Name | Code (BCP 47 / ISO 639-1) | Direction | Primary Script | Required Noto Font Family |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- |
| 1 | **English** | English | `en` | LTR | Latin | Inter / Roboto |
| 2 | **Hindi** | हिन्दी | `hi` | LTR | Devanagari | Noto Sans Devanagari |
| 3 | **Assamese** | অসমীয়া | `as` | LTR | Bengali-Assamese | Noto Sans Bengali |
| 4 | **Bengali** | বাংলা | `bn` | LTR | Bengali | Noto Sans Bengali |
| 5 | **Bodo** | बड़ो | `brx` | LTR | Devanagari | Noto Sans Devanagari |
| 6 | **Dogri** | डोगरी | `doi` | LTR | Devanagari | Noto Sans Devanagari |
| 7 | **Gujarati** | ગુજરાતી | `gu` | LTR | Gujarati | Noto Sans Gujarati |
| 8 | **Kannada** | ಕನ್ನಡ | `kn` | LTR | Kannada | Noto Sans Kannada |
| 9 | **Kashmiri** | कॉशुर / کٲشُر | `ks` | RTL / LTR | Perso-Arabic / Devanagari | Noto Naskh Arabic / Devanagari |
| 10 | **Konkani** | कोंकणी | `kok` | LTR | Devanagari | Noto Sans Devanagari |
| 11 | **Maithili** | मैथिली | `mai` | LTR | Devanagari | Noto Sans Devanagari |
| 12 | **Malayalam** | മലയാളം | `ml` | LTR | Malayalam | Noto Sans Malayalam |
| 13 | **Manipuri (Meitei)** | মৈতৈলোন্ / ꯃꯩꯇꯩꯂꯣꯟ | `mni` | LTR | Bengali / Meetei Mayek | Noto Sans Meetei Mayek / Bengali |
| 14 | **Marathi** | मराठी | `mr` | LTR | Devanagari | Noto Sans Devanagari |
| 15 | **Nepali** | नेपाली | `ne` | LTR | Devanagari | Noto Sans Devanagari |
| 16 | **Odia** | ଓଡ଼ିଆ | `or` | LTR | Odia | Noto Sans Odia |
| 17 | **Punjabi** | ਪੰਜਾਬੀ | `pa` | LTR | Gurmukhi | Noto Sans Gurmukhi |
| 18 | **Sanskrit** | संस्कृतम् | `sa` | LTR | Devanagari | Noto Sans Devanagari |
| 19 | **Santali** | ᱥᱟᱱᱛᱟᱲᱤ | `sat` | LTR | Ol Chiki | Noto Sans Ol Chiki |
| 20 | **Sindhi** | سنڌي / सिंधी | `sd` | RTL / LTR | Arabic / Devanagari | Noto Naskh Arabic / Devanagari |
| 21 | **Tamil** | தமிழ் | `ta` | LTR | Tamil | Noto Sans Tamil |
| 22 | **Telugu** | తెలుగు | `te` | LTR | Telugu | Noto Sans Telugu |
| 23 | **Urdu** | اُردُو | `ur` | RTL | Perso-Arabic | Noto Nastaliq Urdu / Naskh |

---

## 4. Central Localization Architecture Design

```
+--------------------------------------------------------------------------+
|                     UNIVERSAL LANGUAGE REGISTRY                          |
|             (Code, Native Name, Direction, Script, Fallback)             |
+--------------------------------------------------------------------------+
                                     |
         +---------------------------+---------------------------+
         |                           |                           |
         v                           v                           v
+------------------+       +------------------+       +--------------------+
|   DJANGO CORE    |       |   FASTAPI APP    |       | FLUTTER & REACT UI |
| LocaleMiddleware |       | Header / Query   |       | Localizations /    |
| PO/MO Gettext    |       | JSON Bundles     |       | ARB Bundles        |
+------------------+       +------------------+       +--------------------+
         |                           |                           |
         +---------------------------+---------------------------+
                                     |
                                     v
+--------------------------------------------------------------------------+
|                      LOCALE RESOLUTION PIPELINE                          |
|  1. Explicit User Preference (Session / DB User.preferred_language)       |
|  2. Tenant Default Language (Tenant.default_language)                    |
|  3. Accept-Language Header (Browser / App request)                       |
|  4. System Fallback: English (en)                                        |
+--------------------------------------------------------------------------+
```

### 4.1 Django Backend Strategy
1. **Middleware Pipeline:**
   - Place `django.middleware.locale.LocaleMiddleware` immediately after `SessionMiddleware` and before `CommonMiddleware`.
2. **Translation Storage:**
   - Standard GNU gettext catalog: `locale/<lang_code>/LC_MESSAGES/django.po` and compiled `django.mo`.
3. **Template Tag Standardization:**
   - Add `{% load i18n %}` to `templates/core/base_ui.html`.
   - Wrap user-facing strings with `{% trans "String" %}` or `{% blocktrans %}...{% endblocktrans %}`.
4. **HTML Root & Direction Support:**
   - Dynamic HTML tag: `<html lang="{{ LANGUAGE_CODE }}" dir="{% if LANGUAGE_BIDI %}rtl{% else %}ltr{% endif %}">`.

### 4.2 Language Preference Persistence Model
- **User Preference:** Store in session key `django_language` and persist to user profile (`User.preferred_language`).
- **Tenant Default:** Store `default_language` on `Tenant` model in `apps/platform/identity/models.py`.
- **Selector UI:** A dropdown pill in `templates/core/base_ui.html` topbar displaying native names (e.g. "हिन्दी", "বাংলা", "தமிழ்", "English").

---

## 5. Google Cloud Translation Assistance Service Architecture

```
                                  [ New ERP UI String ]
                                            |
                                            v
                             +-----------------------------+
                             | Google Cloud Translation v3 |
                             |   (Backend Worker Script)   |
                             +-----------------------------+
                                            |
                                            v
                             +-----------------------------+
                             |  Draft Translation Catalog  |
                             |      (Marked 'fuzzy')       |
                             +-----------------------------+
                                            |
                                            v
                             +-----------------------------+
                             |  Platform Admin Human Audit |
                             |    (Approve / Refine GST)   |
                             +-----------------------------+
                                            |
                                            v
                             +-----------------------------+
                             | Production django.mo / JSON |
                             +-----------------------------+
```

### Constraints & Safeguards
- **Non-Blocking:** Translation API is **never** invoked synchronously during HTTP request rendering.
- **Cost & Cache Control:** API calls are batched and cached locally via `hashlib.sha256(source_text)`.
- **Glossary Protection:** Critical GST, legal, and financial terms (e.g., "SGST", "CGST", "IGST", "Invoice", "Debit Note", "Reverse Charge") are protected via custom translation glossary to prevent erroneous automatic translations.
- **Backend Key Storage:** `GOOGLE_TRANSLATION_API_KEY` stored exclusively in environment variables; zero exposure in frontend JavaScript.

---

## 6. RTL (Right-to-Left) & Unicode Font Architecture

### 6.1 RTL Support (Urdu, Kashmiri, Sindhi)
- Use standard CSS logical properties in `static/css/master_ui_system.css`:
  - `margin-inline-start`, `margin-inline-end`
  - `padding-inline-start`, `padding-inline-end`
  - `text-align: start` (replaces hardcoded `text-align: left`)
- RTL body class: `body.rtl` applied automatically when `LANGUAGE_BIDI=True`.

### 6.2 Indic PDF Unicode Font Embedding (`xhtml2pdf`)
- Declare `@font-face` blocks with TrueType Unicode fonts in `commerce/templates/commerce/invoice_print.html`:
```css
@font-face {
  font-family: 'NotoSansDevanagari';
  src: url('/static/fonts/NotoSansDevanagari-Regular.ttf');
}
@font-face {
  font-family: 'NotoNastaliqUrdu';
  src: url('/static/fonts/NotoNastaliqUrdu-Regular.ttf');
}
```
- Fallback stack ensures numbers, currencies (₹, $, €), and multi-lingual customer names render without missing glyphs.

---

## 7. Pilot Implementation Plan

### Step-by-Step Pilot Scope
1. **Core Settings & Middleware Setup:**
   - Register `LocaleMiddleware` in `khatapro/settings.py`.
   - Configure `LANGUAGES` tuple containing English (`en`) and Hindi (`hi`).
   - Define `LOCALE_PATHS = [BASE_DIR / 'locale']`.
2. **Topbar Native Language Switcher:**
   - Integrate language dropdown into `templates/core/base_ui.html`.
   - Route selection through `django.views.i18n.set_language`.
3. **Pilot Module Translations (English & Hindi):**
   - Topbar & User Profile menu.
   - Shared Navigation Sidebar (`templates/core/sidebar.html`).
   - POS Terminal & Cart headers.
   - Tax Invoice print view (`commerce/templates/commerce/invoice_print.html`).
4. **Verification:**
   - Confirm language persistence across logout/login.
   - Verify financial numbers and totals remain 100% unaltered.

---
*Report compiled following Phase 1 & Phase 2 audit requirements. Ready for review and implementation approval.*

