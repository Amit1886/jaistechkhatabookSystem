# PHASE 13D-3 — TRANSLATION EXTRACTION REPORT
## STRING EXTRACTION INVENTORY & CLASSIFICATION SUMMARY

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-3  
**Scope:** Discovered String Volume, Structural Breakdown, and Target Languages

---

## 1. EXTRACTION QUANTITATIVE INVENTORY

| Source Category | File Extensions | Extracted Unique Strings | Identified Financial/Governance Terms |
| :--- | :---: | :---: | :---: |
| **Django Templates** | `.html` | 52 | 14 |
| **Python Views & Forms** | `.py` | 14 | 6 |
| **Frontend JavaScript** | `.js` | 4 | 1 |
| **TOTAL INITIAL FACTORY BATCH** | — | **70 Unique Strings** | **21 Governance Protected** |

---

## 2. STRUCTURAL DATA MODEL

Each extracted string record is modeled via `TranslatableString`:
- `string_id`: `44a04d306b6b3e8e` (Deterministic SHA-256 fingerprint)
- `original_text`: `"Your Plan Permissions"`
- `source_app`: `"templates"`
- `source_file`: `"templates/core_settings/user_permissions.html"`
- `line_number`: 17
- `string_type`: `"template"`
- `status`: `"extracted"` (or `"approved"` when resolved by memory)
- `language_code`: `"hi"`
- `is_financial_or_legal`: `False` (Automatically flagged `True` if containing accounting terms)

---

## 3. HIGH-GOVERNANCE SAMPLES IDENTIFIED

The extractor identified critical accounting strings requiring strict terminology governance:
1. `"Trial Balance"` (Source: `ledger/views.py`, Type: `python`, Protected: `True`)
2. `"Debit Voucher"` (Source: `commerce/models.py`, Type: `python`, Protected: `True`)
3. `"General Ledger Summary"` (Source: `templates/reports/roj_namcha.html`, Type: `template`, Protected: `True`)
4. `"Customer Outstanding Bakaya"` (Source: `templates/reports/receipt_report.html`, Type: `template`, Protected: `True`)

**Status:** **ACCURATELY CLASSIFIED & PERSISTED**

