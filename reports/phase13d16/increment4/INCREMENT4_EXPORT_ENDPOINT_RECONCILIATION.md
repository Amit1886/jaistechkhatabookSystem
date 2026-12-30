# INCREMENT 4 — EXPORT ENDPOINT RECONCILIATION REPORT
**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-16 — Increment 4  
**Status:** RECONCILED  

---

## 1. Executive Summary

A full router audit reconciled the 221 discovered export/download/print/share URLs into six functional categories. This reconciliation prevents confusing internal file delivery mechanisms, sample CSV import templates, or binary mobile downloads with user-facing translated business reports.

---

## 2. Six-Category Functional Reconciliation

| Category | Description | Count | Examples | Localization Strategy |
|----------|-------------|:-----:|----------|-----------------------|
| **1. User-Facing Business Exports** | Dynamic reports downloaded by merchants/staff (CSV/XLSX) | 12 | `/billing/wallet/statement/export/`, `/reports/erp/trial-balance/?export=csv`, `/report/intelligence/export/<dim>/` | **Full Multilingual Localization:** Column headers translate dynamically per session language (`en`/`hi`/`mr`/`gu`). Numerical values, IDs, and dates are preserved. |
| **2. Import Templates / Sample Files** | Sample CSV files for bulk data import | 4 | `/app/party/sample-csv/`, `/app/transactions/sample-csv/`, `/commerce/payments/sample-csv/`, `/commerce/products/sample-csv/` | **Strict Machine-Readable English:** Headers remain fixed ASCII schema keys (`name`, `sku`, `price`) so bulk uploading parses reliably without locale corruption. |
| **3. REST ViewSet Generic Exports** | DRF ViewSet `/export/` and `.format` endpoints | 46 | `api/businesses/export/`, `api/invoices/export/`, `api/customers/export/`, `api/products/export/` | **Schema/Data Format Serialization:** Serializes database models to JSON/CSV for API consumers. |
| **4. Print & PDF Document Endpoints** | Printable HTML invoices and downloadable PDF documents | 18 | `/commerce/sales/voucher/<id>/print/`, `/commerce/invoices/<id>/print/`, `/portal/invoices/<id>/pdf/`, `/portal/pay/<token>/invoice.pdf` | **Document Multilingual Rendering:** Rendered with translated metadata, headers, and localized currency formatting. |
| **5. Share Endpoints** | Public token payment links and portal interfaces | 14 | `/portal/pay/<token>/`, `/portal/share/<token>/`, `/content-studio/designs/<pk>/export/` | **Multilingual Recipient Screen:** Recipient views auto-localize according to user preferences or browser language headers. |
| **6. App Releases & Media Downloads** | Binary installer files, APKs, QR codes, and images | 127 | `/api/v1/android/releases/download/`, `/download/apk/`, `/digital-cards/<pk>/qr/download/` | **Binary Stream:** Raw binary payload; localized download landing pages where applicable. |
| **TOTAL** | | **221** | | |

---

## 3. Strict Compliance Rules
- Import sample templates (Category 2) are not counted as missing translations; their English column headers are intentional and required for parser stability.
- User-facing business exports (Category 1) are verified to deliver fully localized column titles in Hindi, Marathi, and Gujarati.

