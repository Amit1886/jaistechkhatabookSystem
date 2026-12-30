# PHASE 13D-6: GLOBAL LANGUAGE REGISTRY REPORT

## Executive Summary
Phase 13D-6 expands Billentra ERP's centralized language registry to **24 global languages** (12 Indian Regional & National + 12 Strategic International Languages) while strictly preserving previously accepted production defaults (`en`, `hi`).

---

## 1. Global Registry Structure & Schema
All metadata is defined centrally in `core_settings/language_registry.py` without requiring duplicate database tables.

### Metadata Schema:
- `code`: ISO 639-1 two-letter language identifier.
- `name`: English display name.
- `native_name`: Autonym in native script (e.g. `हिन्दी`, `বাংলা`, `العربية`, `日本語`).
- `locale_code`: Standard BCP-47 locale code (e.g. `hi_IN`, `ar_SA`, `zh_CN`).
- `direction`: Text flow (`ltr` or `rtl`).
- `enabled`: Production activation gate (`True` for approved production languages, `False` for roadmap).
- `catalog_available`: Boolean indicating compiled binary MO file existence.
- `catalog_version`: Semantic catalog version string.
- `fallback_language`: Resolution fallback code (`en` or `hi`).
- `font_support_status`: TrueType font readiness (`supported`, `requires_custom_font`).
- `pdf_readiness`: ReportLab Platypus rendering capability (`passed`, `requires_font`, `untested`).
- `rtl_readiness`: Directional layout compatibility (`passed`, `pending`, `n/a`).
- `translation_approval_status`: Human verification status (`approved`, `draft`, `untranslated`).

---

## 2. 24 Target Language Matrix

### Indian Regional & National Languages (12):
1. **English (`en`):** Enabled | LTR | Fallback: `en` | Coverage: 100% | Status: **Approved**
2. **Hindi (`hi`):** Enabled | LTR | Fallback: `en` | Coverage: 100% | Status: **Approved**
3. **Bengali (`bn`):** Disabled | LTR | Fallback: `en` | Coverage: 0.0% | Status: Roadmap
4. **Marathi (`mr`):** Disabled | LTR | Fallback: `hi` | Coverage: 0.0% | Status: Roadmap
5. **Gujarati (`gu`):** Disabled | LTR | Fallback: `en` | Coverage: 0.0% | Status: Roadmap
6. **Punjabi (`pa`):** Disabled | LTR | Fallback: `en` | Coverage: 0.0% | Status: Roadmap
7. **Tamil (`ta`):** Disabled | LTR | Fallback: `en` | Coverage: 0.0% | Status: Roadmap
8. **Telugu (`te`):** Disabled | LTR | Fallback: `en` | Coverage: 0.0% | Status: Roadmap
9. **Kannada (`kn`):** Disabled | LTR | Fallback: `en` | Coverage: 0.0% | Status: Roadmap
10. **Malayalam (`ml`):** Disabled | LTR | Fallback: `en` | Coverage: 0.0% | Status: Roadmap
11. **Odia (`or`):** Disabled | LTR | Fallback: `en` | Coverage: 0.0% | Status: Roadmap
12. **Assamese (`as`):** Disabled | LTR | Fallback: `en` | Coverage: 0.0% | Status: Roadmap

### Strategic International Languages (12):
13. **Arabic (`ar`):** Disabled | RTL | Fallback: `en` | Status: Roadmap
14. **Spanish (`es`):** Disabled | LTR | Fallback: `en` | Status: Roadmap
15. **French (`fr`):** Disabled | LTR | Fallback: `en` | Status: Roadmap
16. **German (`de`):** Disabled | LTR | Fallback: `en` | Status: Roadmap
17. **Portuguese (`pt`):** Disabled | LTR | Fallback: `en` | Status: Roadmap
18. **Simplified Chinese (`zh`):** Disabled | LTR | Fallback: `en` | Status: Roadmap
19. **Traditional Chinese (`zh_tw`):** Disabled | LTR | Fallback: `en` | Status: Roadmap
20. **Japanese (`ja`):** Disabled | LTR | Fallback: `en` | Status: Roadmap
21. **Korean (`ko`):** Disabled | LTR | Fallback: `en` | Status: Roadmap
22. **Russian (`ru`):** Disabled | LTR | Fallback: `en` | Status: Roadmap
23. **Indonesian (`id`):** Disabled | LTR | Fallback: `en` | Status: Roadmap
24. **Turkish (`tr`):** Disabled | LTR | Fallback: `en` | Status: Roadmap

