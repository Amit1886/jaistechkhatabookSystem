# BILLENTRA UNIVERSAL DOCUMENT TEMPLATE ENGINE ARCHITECTURE

**Project:** JaisTech ERP / Billentra ERP  
**Core Invariant:** Every document category (`invoice`, `order`, `receipt`, `quotation`, `expense_voucher`, `report`, etc.) maintains its own independent template assignment. Selecting a template for Invoice NEVER affects Order, Receipt, Quotation, or Reports.

---

## 1. Core Service Pipeline

1. `DocumentTemplateResolver.resolve(category, user, company, branch=None)`:
   - Precedence: `User-specific assignment` → `Company-specific assignment` → `Company default` → `System default`.
   - Safe fallback: if an assigned template is disabled/deleted, falls back to the category's system default without HTTP 500.
2. `DocumentContextBuilder.build(category, document_obj, company, template_config)`:
   - Loads company profile (logo, legal name, GSTIN, PAN, bank/UPI, signature) + transaction party snapshot + conditional sections.
3. `DocumentTemplateRenderer.render(template_obj, context)`:
   - Renders the category-specific template with identical financial totals across HTML preview, browser print, and PDF download.
4. `DocumentPDFService` / `DocumentPrintService` / `DocumentExportService`:
   - Uses `accounts.utils.render_to_pdf_bytes` (xhtml2pdf) for PDF, browser-native `window.print()` for web print, and `openpyxl`/CSV for structured report exports.
