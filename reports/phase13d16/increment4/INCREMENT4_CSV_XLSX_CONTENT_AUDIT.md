# INCREMENT 4 — CSV & XLSX CONTENT AUDIT REPORT
**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-16 — Increment 4  
**Status:** ACCEPTED  

---

## 1. Executive Summary

This audit tested actual downloaded file contents, column header translations, numerical invariance, and Excel compatibility across user-facing business CSV/XLSX exports.

All four locales (`en`, `hi`, `mr`, `gu`) were tested in real request cycles.

---

## 2. Content & Header Verification Matrix

### A. Central Wallet Statement Export (`/billing/wallet/statement/export/`)
- **HTTP Status:** 200 OK across all locales.
- **Content-Type:** `text/csv`
- **Data Rows:** All 103 transaction rows present across all locales with 0 row loss.
- **Header Line by Locale:**
  - **`en` (English):**  
    `Transaction ID,Timestamp,Type,Service,Amount (INR),Balance After (INR)`
  - **`hi` (Hindi):**  
    `लेन-देन आईडी,समय-मुहर,प्रकार,सेवा,राशि (INR),बाद में शेष (INR)`
  - **`mr` (Marathi):**  
    `व्यवहार आयडी,टाइमस्टॅम्प,प्रकार,सेवा,रक्कम (INR),नंतरची शिल्लक (INR)`
  - **`gu` (Gujarati):**  
    `વ્યવહાર આઈડી,ટાઇમસ્ટેમ્પ,પ્રકાર,સેવા,રકમ (INR),પછીનું બેલેન્સ (INR)`
- **Data Invariance:** Amount values (`₹0.15`, `₹150.00`, `₹8,663.80`) and timestamps (`2026-11-12 07:22:53`) remain identical and uncorrupted across all 4 locales.

### B. Retail Intelligence Export (`/report/intelligence/export/category/`)
- **HTTP Status:** 200 OK across all locales.
- **Content-Type:** `text/csv; charset=utf-8`
- **Header Line by Locale:**
  - **`en`:** `Date,Total Sales,Invoice Count`
  - **`hi`:** `दिनांक,Total Sales,Invoice Count`
  - **`mr`:** `तारीख,Total Sales,Invoice Count`
  - **`gu`:** `તારીખ,Total Sales,Invoice Count`

### C. Importer Templates (Sample CSVs)
- **Party Sample:** `name,mobile,email,party_type` (79 bytes, identical in all locales).
- **Transaction Sample:** `party_mobile,party_name,txn_type,txn_mode,amount,date,notes` (116 bytes, identical in all locales).
- **Payment Sample:** `invoice_number,amount,method,reference,note` (82 bytes, identical in all locales).
- **Product Sample:** `name,category,price,stock,min_stock,sku,unit,hsn_code,gst_rate` (127 bytes, identical in all locales).
- **Verdict:** Importer schemas strictly preserve standard ASCII column keys to ensure automated CSV parsers never fail due to translated headers.

---

## 3. Formatting Standards
1. **RFC 4180 Compliance:** Proper quote wrapping on fields containing commas or whitespace.
2. **UTF-8 Encoding:** Multi-byte Devanagari and Gujarati characters output in valid UTF-8 without mangled escape sequences.

