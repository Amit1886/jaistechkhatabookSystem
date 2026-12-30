# PHASE 13D-2 — PREFERENCE RESOLUTION REPORT
## AUTHORITATIVE 5-TIER PREFERENCE RESOLUTION ENGINE

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-2  
**Scope:** Preference Precedence, Tenant Isolation, Safe Fallbacks, and Zero Leakage

---

## 1. RESOLUTION HIERARCHY DISCREPANCY RESOLVED

During Phase 13D-1 discovery, a discrepancy was noted between a theoretical 6-tier diagram (which postulated a separate specialized hardware terminal tier) and the actual 5-tier resolution engine implemented in Phase 13C.

### Resolution & Decision:
In Phase 13D-2, the **authoritative 5-tier preference resolution hierarchy** has been finalized and preserved in [`core_settings/locale_service.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core_settings/locale_service.py):
1. **Tier 1:** Explicit Authenticated User Preference (`SettingValue` for definition `user_language`).
2. **Tier 2:** Tenant Default Language (`Tenant.metadata['default_language']`).
3. **Tier 3:** Request Session & Cookie Selection (`django_language`).
4. **Tier 4:** Browser Header Negotiation (`HTTP_ACCEPT_LANGUAGE`).
5. **Tier 5:** System Fallback (`en`).

*Note on Terminals/Kiosks: Dedicated POS or Kiosk stations override language seamlessly at Tier 1 (via dedicated terminal operator accounts) or Tier 2 (via branch tenant metadata) without creating redundant middleware or architectural fragmentation.*

---

## 2. PRECEDENCE EVALUATION RULES & FLOW

```mermaid
flowchart TD
    Req[Incoming Request] --> C1{User Authenticated & Preferred?<br/>SettingValue: user_language}
    C1 -- Yes --> R1[Return User Language]
    C1 -- No --> C2{Tenant Resolved & Default Configured?<br/>Tenant.metadata.default_language}
    C2 -- Yes --> R2[Return Tenant Language]
    C2 -- No --> C3{Session or Cookie Set?<br/>django_language}
    C3 -- Yes --> R3[Return Cookie/Session Language]
    C3 -- No --> C4{Accept-Language Header Matches Enabled?<br/>HTTP_ACCEPT_LANGUAGE}
    C4 -- Yes --> R4[Return Browser Negotiated Language]
    C4 -- No --> R5[Return System Fallback: 'en']
```

---

## 3. SECURITY & TENANT ISOLATION SAFEGUARDS

1. **Zero Cross-Tenant Leakage:**
   - User language queries are strictly scoped to `owner=request.user`. User A modifying their language preference to Hindi (`hi`) has zero effect on User B, even within the same tenant or branch.
   - Tenant default languages are read strictly from `request.tenant.metadata['default_language']`.
2. **Safe Code Sanitization & Rejection:**
   - All inputs are normalized (`lang_code.strip().split('-')[0].lower()`).
   - Every candidate language code is validated against `is_supported_language()`. If an unsupported, disabled (e.g. `ar`), or malicious code is passed, the engine safely bypasses it and falls through to the next valid tier without raising unhandled exceptions.
3. **Zero Financial Mutation:**
   - Language selection is strictly stored in presentation/user configuration models (`SettingValue`, session cookies). No language flags or locale metadata touch `Invoice`, `Payment`, `LedgerTransaction`, or `Wallet` models.

---

## 4. AUTOMATED VERIFICATION EVIDENCE

Test execution results from `scripts/test_phase13d2_language_engine.py`:
```text
[TEST 3] 5-Tier Preference Precedence Resolution:
  Tier 5 Fallback -> 'en' [VERIFIED]
  Tier 4 Accept-Language -> 'hi' [VERIFIED]
  Tier 3 Cookie ('en') overrides Accept-Language ('hi') [VERIFIED]
  Tier 2 Tenant default ('hi') overrides Cookie ('en') [VERIFIED]
  Tier 1 User Preference ('en') overrides Tenant ('hi') and Cookie ('hi') [VERIFIED]

[TEST 4] Tenant & User Preference Isolation:
  User Shadab: hi
  User crm360demo: en
  [PASS] User preferences remain strictly isolated per account.
```

**Status:** **AUTHORITATIVE & VERIFIED**

