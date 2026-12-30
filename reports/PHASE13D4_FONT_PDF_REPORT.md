# PHASE 13D-4: FONT MANAGEMENT & PDF DOCUMENT ENGINE REPORT

## Overview
Rendering multilingual text (Devanagari, Bengali, Gujarati, Punjabi, Tamil, Telugu, and Arabic) in web browsers and PDF engines requires dedicated Unicode font families. Standard PDF Type 1 fonts (Helvetica, Times-Roman) fail with black boxes or square replacement glyphs when encountering non-Latin scripts.

---

## 1. Web Font Management
- **Primary Web Font:** Inter / System UI stack for Latin scripts.
- **Indic Script Support:** Noto Sans Devanagari and system Unicode font fallback (`system-ui, -apple-system, sans-serif`).
- **RTL Script Support:** Noto Sans Arabic fallback stack.
- **Local Embedded Font Asset:** `static/fonts/UniversalIndic.ttc` bundled for offline and intranet deployment.

---

## 2. PDF Document Generation (ReportLab)
- **Engine:** `core_settings/pdf_unicode_engine.py`.
- **TrueType Font Registration:**
  - TrueType fonts are registered with ReportLab's `pdfmetrics`:
    ```python
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    # Registered: UniversalIndic / FreeSans
    ```
- **Document Styling:**
  - Invoice and voucher PDF templates dynamically bind font family based on tenant language and document recipient locale.
  - Indian tax invoices seamlessly render Hindi terms alongside English statutory GST breakdowns.

---

## 3. Localized Document Templates
1. **Invoice Templates:**
   - Headers: `INVOICE` / `कर बीजक (Tax Invoice)`.
   - Table Columns: `Item`, `Quantity`, `Rate`, `Tax`, `Total` / `विवरण`, `मात्रा`, `दर`, `कर`, `कुल राशि`.
2. **Receipt Vouchers:**
   - Labels: `Payment Receipt` / `भुगतान रसीद`.
   - Preserves currency symbol and exact decimal precision.
3. **Ledger & Account Statements:**
   - Debit / Credit headers cleanly rendered with bilingual glossary terms (`नामे (Debit)`, `जमा (Credit)`).

