# PHASE 13D-10 — DYNAMIC UI LOCALIZATION

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 13D-10 Real Browser Visual Acceptance  

---

## 1. Dynamic UI & Script Localization

### A. JavaScript Catalog (`/jsi18n/`)
The JavaScript Catalog view exposes Django's translation API to client-side scripts:
- Automatically loads the catalog for the active session language (`en`, `hi`, `mr`, `gu`).
- Translates dynamic confirmation dialogues (e.g. `Are you sure you want to delete this invoice?`).
- Translates validation error toasts, AJAX responses, and dynamic modal state titles.

### B. Dynamic Navigation Engine
- Sidebar navigation categories and items are evaluated dynamically per user access permissions in `core/templatetags/enterprise_navigation.py`.
- At render time, each category and item label is wrapped in `gettext_trans(label)`.
- Verified that dynamic permission filtering and translation evaluation do not interfere with each other.

### C. Live Language Switching Synchronization
- When the user selects a language in the header dropdown, the form submits to `set_language`.
- `UniversalLocaleMiddleware` synchronizes the cookie selection back to the user's `SettingValue` profile, ensuring seamless persistence across browser refreshes and subsequent portal page requests.

