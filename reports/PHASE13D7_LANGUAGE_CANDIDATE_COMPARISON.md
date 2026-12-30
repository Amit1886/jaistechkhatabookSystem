# PHASE 13D-7: LANGUAGE CANDIDATE COMPARISON REPORT

## Executive Summary
In accordance with Phase 13D-7 requirements, an empirical comparative assessment was conducted across the top three Indian candidate languages from the Global Language Registry:
1. **Marathi (`mr`)**
2. **Bengali (`bn`)**
3. **Gujarati (`gu`)**

The goal is to select **only one** language for the first regional pilot rollout based on factual criteria, technical compatibility, script complexity, and architectural readiness.

---

## 1. Candidate Comparison Matrix

| Evaluation Criteria | Marathi (`mr`) | Bengali (`bn`) | Gujarati (`gu`) |
| :--- | :--- | :--- | :--- |
| **Script Family** | Devanagari (Balbodh) | Eastern Nagari (Bengali) | Gujarati |
| **Font Rendering Status** | **Supported** (`UniversalIndic.ttc` & `Nirmala.ttc`) | Supported (`UniversalIndic.ttc`) | Supported (`UniversalIndic.ttc`) |
| **Font Glyphs & Conjuncts** | Identical font stack to Hindi | Distinct Eastern script glyphs | Distinct rounded headerless script |
| **PDF Rendering Compatibility**| **100% Passed (0 pisa errors)** | Requires separate font testing | Requires separate font testing |
| **Fallback Language Alignment** | **Hindi (`hi`)** (Shared script & vocabulary) | English (`en`) | English (`en`) |
| **Financial Glossary Alignment**| High Sanskrit/Devanagari overlap | Regional eastern terminology | Western mercantile terminology |
| **Direction** | Left-to-Right (LTR) | Left-to-Right (LTR) | Left-to-Right (LTR) |
| **Bilingual Label Precedent** | Direct match with established ERP accounting terms | Moderate | Moderate |
| **Client Parity (Flutter/API)** | Supported | Requires fresh catalog | Requires fresh catalog |

---

## 2. Key Findings
- **Marathi (`mr`)** shares the **Devanagari script** with Hindi (`hi`). The platform's verified font stack (`UniversalIndic.ttc`, `Nirmala.ttc`) and PDF shaper (`pdf_unicode_engine.py`) render Marathi with 100% zero-configuration fidelity.
- **Fallback Synergy:** If a rare or custom string lacks an explicit Marathi translation, falling back to Hindi (`fallback_language: "hi"`) provides an immediate, culturally familiar, script-identical experience for Maharashtra-based commerce users.
- **Bengali (`bn`)** and **Gujarati (`gu`)** remain high-priority roadmap candidates, but require distinct script-specific visual audits before activation.

