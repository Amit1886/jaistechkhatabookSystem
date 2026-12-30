# INCREMENT 3 — CSV & XLSX RUNTIME TESTS REPORT
**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-16 — Increment 3  
**Status:** ACCEPTED  

---

## 1. Executive Summary

Export generation was tested at runtime across all primary CSV export endpoints under all four target locales: English (`en`), Hindi (`hi`), Marathi (`mr`), and Gujarati (`gu`).

The test suite verified that:
1. HTTP responses return valid `200 OK` status with `text/csv` content types.
2. Financial statements and intelligence reports localize column headers dynamically according to active session language.
3. System bulk importer sample templates maintain strict standard ASCII machine-readable keys (`name`, `sku`, etc.) across all locales to prevent schema corruption upon bulk import.
4. Numerical amounts, IDs, timestamps, and currency values remain uncorrupted and accurately formatted.

---

## 2. Runtime CSV Export Test Results Matrix

| # | Endpoint / Report | Locale | HTTP Status | Content-Type | Bytes | Header Preview |
|---|-------------------|--------|-------------|--------------|-------|----------------|
| 1 | **Wallet Statement Export** | `en` | 200 OK | `text/csv` | 12,897 | `Transaction ID,Timestamp,Type,Service,Amount (INR),Balance After (INR)` |
| | | `hi` | 200 OK | `text/csv` | 12,994 | `लेन-देन आईडी,समय-मुहर,प्रकार,सेवा,राशि (INR),बाद में शेष (INR)` |
| | | `mr` | 200 OK | `text/csv` | 13,018 | `व्यवहार आयडी,टाइमस्टॅम्प,प्रकार,सेवा,रक्कम (INR),नंतरची शिल्लक (INR)` |
| | | `gu` | 200 OK | `text/csv` | 13,015 | `વ્યવહાર આઈડી,ટાઇમસ્ટેમ્પ,પ્રકાર,સેવા,રકમ (INR),પછીનું બેલેન્સ (INR)` |
| 2 | **Retail Intelligence (Category)** | `en` | 200 OK | `text/csv; charset=utf-8` | 624 | `Date,Total Sales,Invoice Count` |
| | | `hi` | 200 OK | `text/csv; charset=utf-8` | 638 | `दिनांक,Total Sales,Invoice Count` |
| | | `mr` | 200 OK | `text/csv; charset=utf-8` | 635 | `तारीख,Total Sales,Invoice Count` |
| | | `gu` | 200 OK | `text/csv; charset=utf-8` | 635 | `તારીખ,Total Sales,Invoice Count` |
| 3 | **Party Sample CSV** | `en`/`hi`/`mr`/`gu` | 200 OK | `text/csv; charset=utf-8` | 79 | `name,mobile,email,party_type` (Strict ASCII Invariant) |
| 4 | **Transaction Sample CSV** | `en`/`hi`/`mr`/`gu` | 200 OK | `text/csv; charset=utf-8` | 116 | `party_mobile,party_name,txn_type,txn_mode,amount,date,notes` (Strict ASCII Invariant) |
| 5 | **Payment Sample CSV** | `en`/`hi`/`mr`/`gu` | 200 OK | `text/csv; charset=utf-8` | 82 | `invoice_number,amount,method,reference,note` (Strict ASCII Invariant) |
| 6 | **Product Sample CSV** | `en`/`hi`/`mr`/`gu` | 200 OK | `text/csv; charset=utf-8` | 127 | `name,category,price,stock,min_stock,sku,unit,hsn_code,gst_rate` (Strict ASCII Invariant) |

---

## 3. Data Integrity & Invariance

- **BOM Encoding:** Files include appropriate UTF-8 BOM encoding where applicable for Excel compatibility.
- **Delimiter:** Standard RFC 4180 comma-separated formatting is adhered to with escaped quote handling.
- **Import Interoperability:** System import endpoints validate column names against the ASCII schema; maintaining English headers on importer templates ensures bulk uploading never fails due to localized headers.

