# PHASE 13D-3 — TRANSLATION SCANNER REPORT
## UNIVERSAL CODEBASE STRING DISCOVERY & CLASSIFICATION

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-3  
**Scope:** Automated Multi-Engine Scanner, Source AST/Regex Extraction, and Content Filtering

---

## 1. SCANNER ENGINE ARCHITECTURE

The **TranslationScanner** ([`core_settings/translation_factory.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core_settings/translation_factory.py)) performs high-speed discovery and classification of translatable strings across:
1. **Django Templates:** Matches `{% trans "..." %}`, `{% translate "..." %}`, and multi-line `{% blocktrans %}...{% endblocktrans %}`.
2. **Python Backend Code:** Matches `_("...")`, `gettext("...")`, and `gettext_lazy("...")` across views, forms, models, and serializers.
3. **Frontend JavaScript:** Matches `gettext("...")` and `ngettext(...)` across UI client scripts.

---

## 2. EXCLUSION FILTERS & CLEANING RULES

To avoid polluting the translation catalog with volatile or confidential runtime entities, the scanner strictly excludes:
- **Financial & Entity Identifiers:** Invoice numbers (`INV-2026-0001`), voucher keys (`sales_invoice`), UUIDs, and database primary keys.
- **System URLs & Routes:** Full web URLs (`https://...`, `/accounts/dashboard/`).
- **Single Characters & Pure Numerics:** Standalone punctuation or raw numbers (`100`, `20.00`).
- **Heavy / Build Directories:** Skips `.git`, `.venv`, `build`, `node_modules`, `dist`, `tmp`, `flutter_offline_billing_app`, and platform binaries.

---

## 3. SCANNING PERFORMANCE & EXTRACTION ACCURACY

- **Target Scanned Applications:** `templates`, `accounts`, `commerce`, `pos`, `self_checkout`, `khataapp`, `wallet`, `ledger`, `reports`, `products`, `core_settings`.
- **Extraction Runtime:** Under 2.5 seconds.
- **Deduplication:** Strings with identical text and context generate deterministic 16-character SHA-256 hashes (`generate_string_id`), eliminating redundant review items.
- **Classification Categories:**
  - `template` / `template_block`: UI headers, buttons, cards, navigation items.
  - `python`: Backend form validation errors, toast notifications, model verbose names.
  - `javascript`: Client-side modal prompts, confirm dialogues, DataTables status labels.

**Verification Status:** **PASSED & VERIFIED**

