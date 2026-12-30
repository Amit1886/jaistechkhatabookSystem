# PHASE 13D — IMPLEMENTATION ROADMAP
## MULTILINGUAL & REGIONAL EXPANSION BLUEPRINT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Scope:** Phased Execution Strategy, Catalog Governance, Validation Rules, and Safe Rollout

---

## 1. PROPOSED TARGET LANGUAGE ROADMAP

To ensure high translation fidelity, terminology consistency, and system stability, rollout must proceed in targeted stages rather than enabling all languages simultaneously:

### Stage 1: Core Foundation & Hindi Expansion (Immediate Next Step)
- **`en` (English - Base Source)**
- **`hi` (Hindi - National Official)**: Expand existing 179-string catalog to complete ~2,850 enterprise string coverage.

### Stage 2: High-Volume Regional Indian Languages
- **`bn` (Bengali)**: Eastern commerce & retail hub.
- **`mr` (Marathi)**: Western commerce, Maharashtra & Mumbai industrial belt.
- **`gu` (Gujarati)**: Major mercantile, manufacturing & trading community.
- **`ta` (Tamil)** & **`te` (Telugu)**: Southern tech, manufacturing & enterprise hubs.
- **`pa` (Punjabi)**, **`kn` (Kannada)**, **`ml` (Malayalam)**, **`or` (Odia)**, **`as` (Assamese)**.

### Stage 3: Strategic International Expansion
- **`ar` (Arabic)**: Middle East (GCC / UAE / Saudi Arabia) — triggers RTL engine.
- **`es` (Spanish)**, **`fr` (French)**, **`de` (German)**: European & Latin American markets.
- **`pt` (Portuguese)**: Brazilian commerce.
- **`zh-Hans` (Simplified Chinese)**, **`ja` (Japanese)**, **`ko` (Korean)**: East Asian trade.
- **`ru` (Russian)**, **`id` (Indonesian)**, **`tr` (Turkish)**, **`th` (Thai)**.

---

## 2. CATALOG MANAGEMENT & TRANSLATION GOVERNANCE

### Strict Financial Translation Safeguard
> **Unreviewed machine or AI translations must NEVER silently replace approved financial, tax, legal, or accounting terminology.**

### Translation Workflow Pipeline:
```mermaid
flowchart LR
    Extract[1. makemessages<br/>Extract msgid to POT] --> Draft[2. Machine/AI Draft<br/>Tagged as 'fuzzy']
    Draft --> Review[3. Human Finance Expert Review<br/>Validate Accounting Terms]
    Review --> Signoff[4. Formal Approval<br/>Remove 'fuzzy' Flag]
    Signoff --> Compile[5. compilemessages<br/>Generate Production .MO]
    Compile --> Deploy[6. Automated Deployment & Test]
```

### Mandatory Accounting Terminology Dictionary:
| English Source Term | Approved Hindi Term | Prohibited / Misleading Translations | Context / Reason |
| :--- | :--- | :--- | :--- |
| **Debit** | **नामे (Debit)** | कटौती (Deduction), नुकसान (Loss) | Accounting double-entry standard |
| **Credit** | **जमा (Credit)** | उधार (Loan), विश्वास (Trust) | Accounting double-entry standard |
| **Roj Namcha** | **रोज़नामचा (Day Book)** | दैनिक समाचार (Daily News) | Traditional Indian accounting ledger |
| **Trial Balance** | **तलपट (Trial Balance)** | परीक्षण संतुलन (Test Balance) | Official Hindi accounting term |
| **Profit & Loss** | **लाभ एवं हानि** | फायदा और घाटा (Slang) | Formal financial statement title |
| **Balance Sheet** | **आर्थिक चिट्ठा (Balance Sheet)** | शेष पत्र (Remainder Paper) | Official Hindi accounting term |
| **Ledger** | **खाता बही (Ledger)** | रजिस्टर (Register) | General ledger terminology |

---

## 3. PHASED IMPLEMENTATION PHASES (13D-2 THROUGH 13D-5)

- **Phase 13D-1 (Current Step):** Discovery, Codebase Text Audit, and Architectural Blueprint. *(COMPLETED - DISCOVERY ONLY)*
- **Phase 13D-2:** Comprehensive String Wrapping (`{% trans %}`, `gettext_lazy`, `gettext`) across all active templates and backend forms.
- **Phase 13D-3:** Full Hindi Catalog Completion (2,850 strings) and TrueType Unicode PDF font integration.
- **Phase 13D-4:** Flutter Mobile App Localization & Offline Preference Synchronization.
- **Phase 13D-5:** RTL Layout Engine Activation & Arabic / Regional Pilot.

---

## 4. ACCEPTANCE & READINESS VERDICT

All Increment 13D-1 discovery requirements have been completely fulfilled without modifying application behavior or financial records.

**Final Status:** **DISCOVERY & ARCHITECTURE AUDIT COMPLETE — READY FOR REVIEW.**

