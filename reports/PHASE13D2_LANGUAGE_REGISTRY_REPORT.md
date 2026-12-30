# PHASE 13D-2 — LANGUAGE REGISTRY REPORT
## CENTRALIZED LANGUAGE REGISTRY & METADATA ARCHITECTURE

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-2  
**Scope:** Universal Language Registry, Metadata Specification, and Enablement Governance

---

## 1. ARCHITECTURAL OVERVIEW

Prior to Phase 13D-2, language definitions were loosely represented through Django's basic `LANGUAGES` tuple in settings without standardized metadata covering text direction, font dependencies, catalog compilation states, or translation approval workflows.

Phase 13D-2 introduces the **Universal Language Registry** ([`core_settings/language_registry.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core_settings/language_registry.py)), an immutable, dataclass-driven registry module providing complete language metadata while avoiding unnecessary database schema changes or duplicate preference tables.

---

## 2. CENTRALIZED REGISTRY DATA MODEL

Each language registered in the system is defined by the `LanguageMeta` contract:

```python
@dataclass(frozen=True)
class LanguageMeta:
    code: str                           # ISO 639-1 two-letter language code ('en', 'hi', 'ar')
    name: str                           # English display name ('Hindi', 'Arabic')
    native_name: str                    # Autonym in native script ('हिन्दी', 'العربية')
    locale_code: str                    # Standard locale identifier ('hi_IN', 'ar_SA')
    direction: str = "ltr"              # Text layout direction: "ltr" or "rtl"
    enabled: bool = False               # Active production availability flag
    catalog_available: bool = False     # Physical presence of verified PO/MO files
    catalog_version: str = "1.0"        # Semantic catalog version
    fallback_language: str = "en"       # Target fallback code if key is missing
    font_support_status: str = "supported"  # "supported", "requires_custom_font"
    translation_approval_status: str = "draft"  # "approved", "draft", "untranslated"
```

---

## 3. REGISTRY MEMBERSHIP & GOVERNANCE RULES

In strict adherence to safety rules, **only languages with verified, reviewed production catalogs are enabled for active production routing (`enabled=True`)**. Candidate roadmap languages are registered for architectural foresight but safely marked `enabled=False`:

| Code | English Name | Native Name | Locale Code | Direction | Enabled in Production | Catalog Status | Font Requirement | Approval Status |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`en`** | English | English | `en_US` | LTR | **True** | Available (v1.0) | Standard | **Approved** |
| **`hi`** | Hindi | हिन्दी | `hi_IN` | LTR | **True** | Available (v1.0) | Standard | **Approved** |
| **`bn`** | Bengali | বাংলা | `bn_IN` | LTR | **False** | Pending Review | Requires Custom TTF | Untranslated |
| **`mr`** | Marathi | मराठी | `mr_IN` | LTR | **False** | Pending Review | Supported (Devanagari) | Untranslated |
| **`gu`** | Gujarati | ગુજરાતી | `gu_IN` | LTR | **False** | Pending Review | Requires Custom TTF | Untranslated |
| **`ta`** | Tamil | தமிழ் | `ta_IN` | LTR | **False** | Pending Review | Requires Custom TTF | Untranslated |
| **`te`** | Telugu | తెలుగు | `te_IN` | LTR | **False** | Pending Review | Requires Custom TTF | Untranslated |
| **`ar`** | Arabic | العربية | `ar_SA` | RTL | **False** | Roadmap Candidate | Requires Custom TTF | Untranslated |
| **`es`** | Spanish | Español | `es_ES` | LTR | **False** | Roadmap Candidate | Supported | Untranslated |
| **`fr`** | French | Français | `fr_FR` | LTR | **False** | Roadmap Candidate | Supported | Untranslated |
| **`de`** | German | Deutsch | `de_DE` | LTR | **False** | Roadmap Candidate | Supported | Untranslated |

---

## 4. REGISTRY API & HELPER METHODS

The registry exposes four authoritative access methods used across middlewares, serializers, and resolvers:
- `get_registered_language(lang_code) -> Optional[LanguageMeta]`: Normalized lookup returning language metadata.
- `get_enabled_languages() -> List[LanguageMeta]`: Returns only languages actively approved for end-user selection (`['en', 'hi']`).
- `get_all_registered_languages() -> List[LanguageMeta]`: Returns complete registry for catalog auditing.
- `is_language_enabled(lang_code) -> bool`: Fast boolean validation ensuring unverified codes are safely rejected.

---

## 5. VERIFICATION EVIDENCE

Test execution from `scripts/test_phase13d2_language_engine.py`:
```text
[TEST 1] Language Registry Verification:
  Enabled languages in registry: ['en', 'hi']
  [PASS] Language registry accurately distinguishes enabled vs. roadmap targets.
[TEST 2] Safe Rejection of Unsupported / Disabled Codes:
  [PASS] Disabled, roadmap, and arbitrary language codes are safely rejected.
```

**Status:** **APPROVED & FULLY INTEGRATED**

