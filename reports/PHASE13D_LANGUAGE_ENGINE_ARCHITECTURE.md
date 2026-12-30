# PHASE 13D — LANGUAGE ENGINE ARCHITECTURE
## INCREMENT 13D-1: CENTRALIZED PREFERENCE & RESOLUTION PIPELINE

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Scope:** Architectural Design for Multilingual Resolution, Preference Inheritance, and Precedence Rules

---

## 1. CENTRALIZED 6-TIER RESOLUTION ENGINE

Building on the verified Phase 13C baseline ([`core_settings/locale_service.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core_settings/locale_service.py)), Phase 13D formalizes an enterprise 6-tier language resolution hierarchy:

```mermaid
flowchart TD
    Req[Incoming HTTP / API Request] --> T1{1. Explicit Query Param?<br/>?lang=hi}
    T1 -- Yes --> S1[Activate & Persist to Session/Cookie]
    T1 -- No --> T2{2. Authenticated User Preference?<br/>SettingValue: user_language}
    T2 -- Found --> S2[Activate User Language]
    T2 -- None --> T3{3. Portal / Shell Context?<br/>Kiosk / POS Terminal Override}
    T3 -- Overridden --> S3[Activate Portal Language]
    T3 -- None --> T4{4. Tenant Default Language?<br/>Tenant.metadata.default_language}
    T4 -- Found --> S4[Activate Tenant Language]
    T4 -- None --> T5{5. Request Cookie / Session?<br/>django_language}
    T5 -- Found --> S5[Activate Cookie Language]
    T5 -- None --> T6{6. Client Accept-Language Header?<br/>HTTP_ACCEPT_LANGUAGE}
    T6 -- Supported --> S6[Activate Browser Language]
    T6 -- Unsupported --> Fallback[7. System Fallback: en]
```

### Tier Precedence Rules:
1. **Tier 1 (Explicit Request Override):** Query parameter `?lang=<code>` or POST to `set_language`. Persists directly into session, cookie, and (if authenticated) user preferences.
2. **Tier 2 (Authenticated User Preference):** Stored in `SettingValue` keyed to `user_language`. Guaranteed isolation per individual user profile across all tenant branches.
3. **Tier 3 (Portal / Terminal Override):** Specialized hardware environments (e.g., dedicated POS billing stations or Self-Checkout Kiosks) can specify a fixed customer-facing language via terminal configuration without altering cashier accounts.
4. **Tier 4 (Tenant / Company Default):** Configured in `Tenant.metadata['default_language']`. Ensures that newly registered users or anonymous client portal visitors default to the organization's regional language.
5. **Tier 5 (Session & Cookie):** Standard Django `django_language` cookie and session keys ensure persistence for anonymous browsers.
6. **Tier 6 (Client Header Negotiation):** Evaluates `HTTP_ACCEPT_LANGUAGE` from browser or mobile API client. Matches against the list of active `settings.LANGUAGES`.
7. **Tier 7 (System Fallback):** Defaults cleanly to `en` (English) if no matching or supported language is identified.

---

## 2. PREFERENCE STORAGE ARCHITECTURE (NO DUPLICATION)

In compliance with strict safety rules, **zero duplicate database models or preference tables are introduced**:
- **User Preference:** Uses existing `SettingDefinition(key='user_language')` and `SettingValue(owner=user, value=lang_code)`.
- **Tenant Preference:** Uses existing `Tenant.metadata['default_language']` JSON field.
- **Branch Preference:** Uses existing `Branch.metadata['default_language']` if multi-branch regional localization is enabled.
- **Terminal Preference:** Stored in POS / Kiosk station config JSON.

---

## 3. MULTI-PORTAL LOCALIZATION INHERITANCE

| Portal / Shell | User Persona | Resolution Strategy | Selector UI Placement |
| :--- | :--- | :--- | :--- |
| **Enterprise / Management Portal** | Admins, Finance, HR | Tiers 1, 2, 4, 5, 7 | Topbar navbar ([`_language_selector.html`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/templates/core/_language_selector.html)) |
| **Superadmin Dashboard (Jazzmin)** | Platform Operators | Jazzmin standard `language_chooser: True` | User menu dropdown |
| **Point of Sale (POS)** | Cashiers, Store Operators | Terminal config override -> Cashier profile | Fixed POS status bar pill |
| **Self-Checkout Kiosk** | Customers / Shoppers | Interactive on-screen language switcher pill | Top-right header banner |
| **Vendor / Supplier Portal** | External Vendors | Vendor profile preference -> Cookie | Public portal topbar |
| **Flutter Mobile App** | Mobile Billing Agents | Syncs with Django `/api/v1/user/profile/` | Mobile Settings drawer & offline fallback |

---

## 4. API & MOBILE CLIENT INTEGRATION

1. **Accept-Language Header Evaluation:** The Django REST Framework views and standard JSON endpoints inspect `HTTP_ACCEPT_LANGUAGE` to return localized validation errors and message strings.
2. **Profile Sync Endpoint:** `/api/v1/user/settings/` provides read and write access to `user_language`, enabling Flutter and desktop apps to synchronize language preferences seamlessly with the backend.
3. **Offline Mobile Fallback:** The Flutter application caches the last active locale locally using `SharedPreferences` so that offline billing mode operates in the user's preferred language without requiring server connectivity.

