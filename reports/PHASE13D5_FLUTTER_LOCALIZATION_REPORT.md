# PHASE 13D-5: FLUTTER MOBILE CLIENT LOCALIZATION REPORT

## Executive Summary
Phase 13D-5 connects the mobile client architecture (`flutter_app`) to the centralized Billentra backend localization engine without rewriting existing views or breaking JWT token authentication.

---

## 1. Flutter Locale Service Architecture
- **Location:** `flutter_app/lib/services/locale_service.dart`
- **Key Features:**
  - **Dynamic Locale Loading:** Integrates with backend endpoints `GET /settings/api/locale/config/` and `GET /settings/api/locale/regional-profile/`.
  - **Local Persistence:** Caches user selection securely via `FlutterSecureStorage` (`key: 'user_language'`).
  - **Preference Syncing:** Automatically pushes user language updates to `POST /settings/api/locale/preference/` when authenticated.
  - **Built-in Offline Catalog:** Ships with robust embedded English and Hindi fallback dictionaries to guarantee offline functionality.
  - **Safe Fallback Chain:** Resolves key -> Active language catalog -> English fallback -> Raw key name.

---

## 2. API Client Integration
- **Location:** `flutter_app/lib/services/api_client.dart`
- **Header Injection:** All outbound HTTP calls dynamically include:
  ```dart
  'Accept-Language': userLanguage,
  ```
- **JWT Integrity:** Retains standard `Authorization: Bearer <token>` and refresh mechanics without modification.

---

## 3. Directional & Formatting Readiness
- Detects RTL orientation (`isRtl`) for Arabic readiness while keeping Hindi and English as the active production targets.
- Local currency and number formatting helpers format values using received regional profile symbols (`₹`, `.`, `,`).

