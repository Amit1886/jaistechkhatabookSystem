# PHASE 13D-3 — TRANSLATION WORKFLOW REPORT
## SIX-STAGE TRANSLATION LIFECYCLE & STATE MACHINE

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-3  
**Scope:** Lifecycle State Transitions, Human Review Gates, and Rejection Handling

---

## 1. STATE MACHINE SPECIFICATION

The **TranslationWorkflowService** ([`core_settings/translation_factory.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core_settings/translation_factory.py)) enforces a 6-stage lifecycle for every translatable string:

```mermaid
stateDiagram-v2
    [*] --> Discovered: Scanner identifies text in codebase
    Discovered --> Extracted: String ID & source metadata created
    Extracted --> Draft: AI or Translator draft proposed
    Draft --> ReviewPending: Submitted for human verification
    ReviewPending --> Approved: Staff / Admin approves translation
    ReviewPending --> Draft: Rejected (reason logged in context)
    Approved --> Compiled: Included in verified production PO/MO
    Compiled --> [*]
```

---

## 2. STATE TRANSITION RULES & POLICY

| State | Entry Condition | Mutation Permissions | Production Visibility |
| :--- | :--- | :--- | :--- |
| **`discovered`** | Identified by scanner regex | Automated scanner | Hidden |
| **`extracted`** | Parsed into `TranslatableString` | Automated scanner | Hidden |
| **`draft`** | Initial machine/AI translation populated | Translation Engine | Hidden |
| **`review_pending`** | Draft submitted for review | Translators | Hidden |
| **`approved`** | Vetted and approved by human reviewer | Authorized Staff / Superadmin | Ready for compiler |
| **`compiled`** | Embedded in verified production PO/MO | Safe Catalog Compiler | **Active in Production** |

---

## 3. STRICT AI TRANSLATION QUARANTINE

> **Core Policy: Unreviewed AI or machine translations must NEVER transition directly from `draft` to `approved` or `compiled`.**

- Machine/AI drafts are permanently quarantined in `draft` or `review_pending` status.
- Every approval requires an authenticated staff user (`user.is_staff or user.is_superuser`). The approving username and ISO timestamp are persisted in `approved_by` and `approved_at`.

---

## 4. VERIFICATION EVIDENCE

From `scripts/test_phase13d3_translation_factory.py`:
```text
[TEST 4] Translation Workflow State Transitions:
  Submitted Draft -> Status: review_pending [PASS]
  Prohibited Financial Translation Blocked: 'Governance violation: Translation contains prohibited financial term 'परीक्षण संतुलन' for 'Trial Balance'.' [PASS]
  Valid Human Approval -> Status: approved [PASS]
  Rejection -> Returned to draft status [PASS]
```

**Status:** **STATE MACHINE FULLY OPERATIONAL**

