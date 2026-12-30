# PHASE 13D — LANGUAGE COVERAGE MATRIX
## INCREMENT 13D-1: USER-FACING TEXT & MODULE AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Scope:** Quantitative String Discovery, Template Inventory, and App-by-App Coverage

---

## 1. COMPREHENSIVE APPLICATION COVERAGE AUDIT

The table below catalogs user-facing text coverage across all primary operational domains of JaisTech ERP:

| Functional App / Domain | Active Templates | User-Facing Strings (Est.) | Current I18N Tagging | PO Coverage (Hi) | Risk / Complexity Level | Primary String Gaps |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Authentication & Profile** (`accounts`) | 12 | 145 | High (80%) | 95% | Low | Password reset emails, multi-factor auth prompts |
| **Core Layout & Topbar** (`templates/core`) | 8 | 90 | High (90%) | 95% | Low | Dynamic notification dropdown items |
| **Settings & Permissions** (`core_settings`) | 14 | 210 | Moderate (50%) | 60% | Medium | Dynamic category names, role capability descriptions |
| **Commerce & Invoicing** (`commerce`) | 22 | 380 | Moderate (40%) | 45% | High | Status badges (Paid/Unpaid), invoice item headers, payment modal text |
| **Point of Sale (POS)** (`pos`) | 10 | 260 | Low (15%) | 20% | High | Quick keys, cash drawer prompts, thermal receipt template strings |
| **Self-Checkout Kiosk** (`self_checkout`) | 8 | 190 | Low (10%) | 15% | High | Touchscreen flow instructions, kiosk audio/visual cues, payment timers |
| **Khata & Parties** (`khataapp`) | 14 | 240 | Moderate (45%) | 50% | Medium | "You Got" / "You Gave" labels, reminder SMS/WhatsApp templates |
| **Central Wallet** (`wallet`) | 8 | 170 | Low (20%) | 20% | Medium | Recharge statuses, webhook logs, paise conversion descriptions |
| **Accounting & General Ledger** (`ledger`) | 16 | 320 | Low (10%) | 15% | Critical | Group heads, Debit/Credit summaries, journal voucher modals |
| **Reports (Roj Namcha, Bank Book)** (`reports`) | 18 | 340 | Low (15%) | 20% | High | Filter forms, table column titles, scheduled delivery configuration modals |
| **Inventory & Products** (`products`) | 12 | 220 | Low (15%) | 15% | Medium | Low stock alert banners, barcode scanning UI, unit dropdowns |
| **Customer Support & Query** (`support`) | 6 | 110 | Low (10%) | 10% | Low | Ticket priorities, status chips, resolution notes |
| **Flutter Mobile App** (`flutter_offline_billing_app`) | N/A (Dart) | 480 | Zero (0%) | 0% | Critical | Hardcoded English strings across all screens, buttons, and dialogs |
| **TOTAL UNIVERSE** | **168** | **~2,955** | **~24% Tagged** | **179 Strings in PO** | **Enterprise Scale** | **Document, Report, and Mobile synchronization** |

---

## 2. DISCOVERED TEXT PATTERNS & CODE ARTIFACTS

### A. Python Backend Strings
- **Model Field Verbose Names:** Only ~35% of model fields currently declare `verbose_name=_("...")`.
- **Form Validation Errors:** `ValidationError("Invalid mobile number")` across forms frequently lacks `gettext_lazy`.
- **Django Messages & Toasts:** `messages.success(request, "Invoice generated successfully")` strings predominantly hardcoded.
- **API Error Responses:** DRF / JSON views returning `{"error": "Unauthorized access"}` strings lack dynamic translation.

### B. JavaScript Client-Side Strings
- **Modals & Confirmation Prompts:** `confirm("Are you sure you want to delete?")` found in multiple legacy list templates without `gettext()`.
- **Dynamic Table Rendering:** DataTables and custom AJAX rendering scripts inject hardcoded English DOM elements.

### C. Output Documents & Messengers
- **PDF Headers & Cell Titles:** Generated directly via ReportLab canvas strings with no translation filter.
- **Excel Column Headers:** OpenPyXL worksheets populate English header tuples.
- **WhatsApp Automated Notifications:** Hub message body templates contain hardcoded English strings.

---

## 3. EXCLUSIONS & NON-TRANSLATABLE DATA ARTIFACTS

To ensure database integrity and zero financial calculation drift, the following are strictly **excluded** from the translation catalog:
1. **Financial Identifiers:** Currency codes (`INR`, `USD`), GST identification numbers, HSN/SAC codes.
2. **Database Primary Keys & Foreign Codes:** Voucher type keys (`sales_invoice`, `receipt`, `contra`), Status enums (`paid`, `unpaid`, `pending`).
3. **Audit Log Metadata:** System error tracebacks, API status tokens, URL routes, model field names.
4. **Third-Party API Enums:** Razorpay, Cashfree, and Meta Cloud API webhook events.

