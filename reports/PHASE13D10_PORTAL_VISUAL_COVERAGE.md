# PHASE 13D-10 — PORTAL VISUAL COVERAGE AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 13D-10 Real Browser Visual Acceptance  

---

## 1. Visual Verification Overview

Visual inspection of real browser screenshots across all 15 portals verified that:
1. **Dynamic Language Selector Active:**
   - The topbar language dropdown (`<select name="language">`) is present, fully styled, and accurately marks the selected language (`en`, `hi`, `mr`, `gu`).
2. **Sidebar Navigation Alignment:**
   - 100% of sidebar links render translated terms in real Chrome.
   - Devanagari (Hindi, Marathi) and Gujarati scripts do not overflow the 260px sidebar container.
   - Active route highlighting is preserved when switching languages.
3. **Card Titles and Headers:**
   - KPI cards, table column headers, and action buttons dynamically render corresponding translations.
4. **Table Data Integrity:**
   - Financial numbers, currencies (₹), invoice amounts, dates, and party names remain unaltered and correctly formatted.

