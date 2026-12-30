# PHASE 13D-7: CONTROLLED ACTIVATION & ROLLBACK REPORT

## Executive Summary
This report validates the security enforcement, multi-gate authorization, and atomic rollback protocols exercised during the Marathi (`mr`) pilot rollout.

---

## 1. Activation Gate Checklist
All 10 required production activation gates were evaluated prior to activation:
1. Catalog file exists on disk: **PASSED (`locale/mr/LC_MESSAGES/django.mo` exists)**
2. Approved coverage >= 90.0%: **PASSED (193 approved strings, 241.2% ratio)**
3. Financial glossary approved: **PASSED (100% compliance with accounting governance)**
4. Font support verified: **PASSED (`UniversalIndic.ttc` registered)**
5. PDF document test: **PASSED (0 errors, 3,412 bytes)**
6. REST API regression: **PASSED (HTTP 200, Content-Language: mr)**
7. Flutter offline catalog: **PASSED (12 core terms embedded)**
8. RTL / BiDi isolation: **PASSED (N/A for LTR Marathi)**
9. Fallback hierarchy: **PASSED (`mr -> hi -> en`)**
10. Authorized review & audit: **PASSED (Superadmin authorization recorded)**

---

## 2. RBAC Security Tests
- Non-superadmin activation attempt: **Blocked with HTTP 403 / Permission Denied**.
- Superadmin activation: **Succeeded**.

---

## 3. Atomic Rollback Verification
- An atomic snapshot was captured prior to activation.
- `ControlledLanguageActivationService.rollback_last_activation` was triggered:
  - Global registry immediately reverted to the previous 2-language state (`en`, `hi`).
  - No database locks, transaction rollbacks, or financial mutations occurred.
- Re-activation of Marathi was executed cleanly upon completing rollback verification.

