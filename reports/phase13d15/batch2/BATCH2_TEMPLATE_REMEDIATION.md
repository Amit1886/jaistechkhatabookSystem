# PHASE 13D-15 — BATCH 2: TEMPLATE REMEDIATION REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-15 — Batch 2  
**Date:** November 12, 2026  

---

## 1. Remediation Scope & Standard

All template files associated with the 6 priority pages were inspected and remediated according to the Universal Localization Quality Standard:
1. `{% load i18n %}` declared at the very top of each file/fragment.
2. Every user-visible static string enclosed in `{% trans "..." %}` or `{% blocktrans %}...{% endblocktrans %}`.
3. Form labels, button texts, table headers, breadcrumbs, search placeholders, modal titles, and empty states fully internationalized.
4. Preserved existing IDs, CSS classes, HTMX attributes (`hx-get`, `hx-target`), Alpine.js bindings, and Django template syntax.
5. Zero drift in financial rendering, currency formatters, or decimal tags (`|floatformat:2`).

---

## 2. Remediated Templates

### A. `khataapp/templates/khataapp/transaction_list.html`
- **File:** `khataapp/templates/khataapp/transaction_list.html`
- **Changes:**
  - Added `{% load i18n %}`.
  - Localized page header ("All Transactions"), breadcrumbs ("Dashboard", "Transactions").
  - Localized filter form ("Party", "Select Party", "Type", "All Types", "Credit (Cash In)", "Debit (Cash Out)", "From Date", "To Date", "Filter", "Clear").
  - Localized action buttons ("Export CSV", "Add Transaction").
  - Localized table headers ("Date", "Party Name", "Type", "Amount", "Description", "Actions").
  - Localized pagination controls ("Previous", "Page", "of", "Next").
- **Quality Check:** `PASS ✓` via `universal_template_scanner.py`.

### B. `khataapp/templates/khataapp/partials/transaction_list_rows.html`
- **File:** `khataapp/templates/khataapp/partials/transaction_list_rows.html`
- **Changes:**
  - Added `{% load i18n %}`.
  - Localized badges ("Credit", "Debit", "Cash", "Online", "Bank").
  - Localized action titles ("Edit Transaction", "Delete Transaction").
  - Localized empty state ("No transactions found for the selected criteria.").
- **Quality Check:** `PASS ✓` via `universal_template_scanner.py`.

### C. `templates/reports/erp/trial_balance.html`
- **File:** `templates/reports/erp/trial_balance.html`
- **Changes:**
  - Added `{% load i18n %}`.
  - Localized report header ("Trial Balance Report"), subtitle ("Summary of ledger account debit and credit balances").
  - Localized action buttons ("Print Report", "Export to Excel").
  - Localized filter form ("As of Date", "Apply Filter").
  - Localized table column headers ("Account Code", "Account Name", "Group / Type", "Debit Balance", "Credit Balance").
  - Localized totals summary row ("Total", "Difference").
  - Localized empty state ("No ledger accounts found for this period.").
- **Quality Check:** `PASS ✓` via `universal_template_scanner.py`.

### D. `templates/reports/profit_loss.html`
- **File:** `templates/reports/profit_loss.html`
- **Changes:**
  - Added `{% load i18n %}`.
  - Localized header ("Profit & Loss Statement"), sub-header ("Comprehensive statement of income and expenditure").
  - Localized date filter controls ("From Date", "To Date", "Generate Report").
  - Localized financial statement section titles:
    - "Trading Account / Gross Margin"
    - "Direct Incomes / Sales"
    - "Direct Expenses / Cost of Goods Sold"
    - "Gross Profit" / "Gross Loss"
    - "Indirect Incomes"
    - "Indirect Expenses / Operating Overheads"
    - "Net Profit" / "Net Loss"
  - Localized KPI metric card titles and summary indicators.
- **Quality Check:** `PASS ✓` via `universal_template_scanner.py`.

### E. `templates/ledger/journal_voucher_list.html`
- **File:** `templates/ledger/journal_voucher_list.html`
- **Changes:**
  - Added `{% load i18n %}`.
  - Localized header ("Journal Vouchers"), breadcrumb navigation.
  - Localized primary action button ("Create Journal Voucher").
  - Localized search input placeholder ("Search by voucher number or narration...").
  - Localized filter controls ("Status", "All Statuses", "Draft", "Posted", "Void").
  - Localized table column headers ("Voucher Number", "Voucher Date", "Narration / Reference", "Total Amount", "Status", "Actions").
  - Localized row actions ("View Voucher", "Print Voucher", "Post Voucher").
  - Localized empty state ("No journal vouchers recorded yet.").
- **Quality Check:** `PASS ✓` via `universal_template_scanner.py`.

### F. `templates/ledger/stock_transfer_list.html`
- **File:** `templates/ledger/stock_transfer_list.html`
- **Changes:**
  - Added `{% load i18n %}`.
  - Localized header ("Stock Transfers"), sub-header ("Inter-warehouse inventory movements").
  - Localized primary action button ("New Stock Transfer").
  - Localized filter controls ("Source Warehouse", "Destination Warehouse", "Status", "All Statuses", "Pending", "In Transit", "Completed", "Cancelled").
  - Localized table column headers ("Transfer #", "Source Warehouse", "Destination Warehouse", "Date", "Items Count", "Status", "Actions").
  - Localized row actions ("View Transfer", "Receive Stock", "Print Transfer Note").
  - Localized empty state ("No stock transfer records found.").
- **Quality Check:** `PASS ✓` via `universal_template_scanner.py`.

### G. `commerce/templates/commerce/sales_order_list.html`
- **File:** `commerce/templates/commerce/sales_order_list.html`
- **Audit:**
  - Audited and verified already fully wrapped in `{% trans %}` across all headers, action buttons, filter dropdowns, and table rows.
- **Quality Check:** `PASS ✓` via `universal_template_scanner.py`.

---

## 3. Scanner Verification Results

All 31 verified templates across the system (24 Batch 1 templates + 7 Batch 2 templates) passed the CI template scanner check with **0 errors and 0 missing translation tags**.

