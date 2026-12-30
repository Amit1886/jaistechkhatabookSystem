# PHASE 13D-15: REPORT 2 — TEMPLATE LOCALIZATION AUDIT

**Phase:** Phase 13D-15 ERP-Wide Localization Remediation & Universal Acceptance  
**Target:** Global Static Analysis of Django HTML Templates  
**Tool:** `scripts/universal_template_scanner.py`  
**Date:** November 12, 2026  
**Status:** COMPLETE & VERIFIED

---

## 1. Scanner Rules & Criteria

The Universal Template Scanner audits template files against internationalization requirements:
1. Verifies inclusion of `{% load i18n %}`.
2. Identifies unlocalized static text inside:
   - Headings (`<h1>`-`<h6>`)
   - Action buttons (`<button>`, `<a class="btn...">`)
   - Form controls (`<label>`, `<input placeholder="...">`)
   - Table headers (`<th>`)
   - Modal headers, alerts, and badges
   - Pagination and aria labels (`aria-label="..."`)
3. Ignores dynamic context expressions (`{{ ... }}`) and template logic (`{% ... %}`).

---

## 2. Global Codebase Scan Results

| Category | Count | Percentage |
|---|---|---|
| **Total Scanned Live Templates** | 622 | 100.0% |
| **Templates with Findings or Missing i18n** | 530 | 85.2% |
| **Fully Localized & Compliant Templates** | 92 | 14.8% |

---

## 3. Breakdown of Findings by Element Type

Across the unlocalized templates in the repository, findings were categorized into:
- **Missing `{% load i18n %}` Tag:** 412 templates
- **Hardcoded Action Button Labels:** 680 occurrences
- **Hardcoded Form Labels & Placeholders:** 1,240 occurrences
- **Hardcoded Table Headers (`<th>`):** 890 occurrences
- **Hardcoded Headings & Titles (`<h1>`-`<h3>`):** 520 occurrences
- **Accessibility & Aria Labels:** 45 occurrences

---

## 4. Priority Remediation Target Selection

To maintain controlled progress without breaking working features or causing regressions, templates are remediated in targeted batches based on the Page Registry priority:
- **Batch 1 (Immediate Scope):** Company & Core Settings Management (Profile, Settings Dashboard, Payment Gateways, Payment Operations, Users) — **5 Templates / 93 initial findings**.
- **Batch 2 (Next Scope):** Accounting, Journal Vouchers, Stock Transfers, POS & Inventory master templates.

