# PHASE 13D-7: PILOT LANGUAGE SELECTION DECISION

## Decision Record
- **Selected Pilot Language:** **Marathi (`mr`)**
- **Autonym / Native Name:** **मराठी**
- **Locale Code:** `mr_IN`
- **Fallback Hierarchy:** `mr` -> `hi` (Hindi) -> `en` (English)
- **Selection Date:** 2026-11-11
- **Authorized Reviewer:** Universal QA & Architecture Governance

---

## 1. Justification & Evidence
1. **Zero Glyph Distortion in PDF Engine:**
   Marathi uses the Devanagari script, which is already registered and verified in ReportLab Platypus and Pisa through `core_settings/pdf_unicode_engine.py`. Test compilation of Marathi tax invoices and receipts produced **0 pisa errors** and generated pristine vector glyphs.
2. **Linguistic & Commercial Synergies:**
   Maharashtra represents a primary commercial corridor for Indian SMEs, wholesale distributors, and retail GST taxpayers. Established banking and accounting terms in Marathi (`नावे / जमा`, `ताळेबंद`, `तेरीज पत्रक`) map directly to statutory Indian accounting standards.
3. **Controlled Fallback Safety:**
   Configuring `fallback_language: "hi"` guarantees that any unreviewed custom strings will render in Hindi Devanagari rather than reverting to raw English strings or missing keys.
4. **Controlled Rollout Constraint:**
   In compliance with Phase 13D-7 restrictions, **only Marathi (`mr`)** was activated. Bengali (`bn`), Gujarati (`gu`), and all other candidates remain strictly disabled (`enabled=False`).

