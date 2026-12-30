# PHASE 13D-5: PDF UNICODE & FONT ENGINE REPORT

## Executive Summary
Rendering non-Latin scripts (Devanagari, Bengali, Gujarati, Punjabi, Tamil, Telugu, and Arabic) in PDF format requires specialized TrueType font embedding and complex script shaping.

---

## 1. Unicode Font Architecture
- **Engine Module:** `core_settings/pdf_unicode_engine.py`
- **Font Assets:**
  - Portable static asset: `static/fonts/UniversalIndic.ttc`.
  - Windows platform fallback: `C:/Windows/Fonts/Nirmala.ttc`.
- **Registration Pipeline:** Registered via ReportLab's `pdfmetrics.registerFont(TTFont('UniversalIndic', ...))`.

---

## 2. Template PDF Styling (xhtml2pdf / Pisa)
In `templates/ledger/receipt_pdf.html`:
```css
@font-face {
  font-family: 'UniversalIndic';
  src: url('C:/Windows/Fonts/Nirmala.ttc#0');
}
body {
  font-family: 'UniversalIndic', Arial, sans-serif;
  font-size: 10.5pt;
  color: #111827;
}
```

---

## 3. Test & Compilation Evidence
- Executed synthetic PDF generation with Hindi text, Indian currency symbols (`₹`), party names, and ledger narration.
- Result: **0 pisa errors (`pisa_status.err == 0`)**, clean vector glyph rendering without square box replacement artifacts or text overflow.

