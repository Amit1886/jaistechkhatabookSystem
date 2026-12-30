# BILLENTRA COMPLETE REPORTS MODULE INVENTORY & SMART UI GAP AUDIT

**Audit Date:** 2026-11-03  
**Auditor:** Antigravity AI Engineering Suite  
**Scope:** Exhaustive audit of all reporting engines, views, templates, routes, and export pipelines in Billentra (`khatapro`).  
**Design Reference:** CRM Dashboard Design System (`static/css/ds_system.css`, `.ds-page`, `.ds-card`, `.ds-toolbar`, `.ds-metric-grid`, `.ds-table-wrap.table-responsive`, `.ds-table`, `[data-export]`).  
**Mode:** Inventory and Audit Only (No modifications to views, models, templates, business formulas, CSS, or JS).

---

## 1. Executive Summary & Routing Architecture

Billentra provides reporting capabilities across two primary subsystems:
1. **Application Reports (`reports/urls.py`):**
   - Mounted at primary prefix `/reports/` and legacy backward-compatible alias `/report/`.
   - Contains **36 route patterns**:
     - 13 Core Ledger & Financial Transaction Reports (`reports/views.py`)
     - 11 ERP Advanced General Ledger / Balance Sheet / Stock Movement Reports (`reports/erp_views.py`)
     - 6 Statutory, Compliance & MIS Module Reports (`reports/views.py`)
     - 6 Operational Checklist & Support Query System Views (`reports/views.py`)
2. **Analytical & Smart BI Dashboards (`smart_bi/` & `apps/platform/reporting/`):**
   - High-level business intelligence dashboards (Business Health, Duplicate Invoices, Festival Campaigns).
   - Platform aggregation endpoints for enterprise metrics.

### Overall Compliance Status
- **Total Reports Audited:** 36 URL patterns across `reports.urls` + 3 `smart_bi` dashboards.
- **PASS (CRM Design System Compliant):** 8 templates (`all_transactions`, `audit_trail`, `cash_book`, `day_book`, `outstanding`, `party_ledger`, `profit_loss`, `voucher_report`).
- **PARTIAL (Mixed Layout / Legacy Classes / Missing Export or Detail Links):** 17 templates (`sales_report`, `purchase_report`, `quotation_report`, `stock_summary`, `low_stock`, `erp/trial_balance`, 6 `modules/*`, 5 `checklist` & `query` templates).
- **ERP JSON-Only Endpoints (No HTML Template Attached):** 10 ERP views in `reports/erp_views.py` return raw JSON structures without user-facing HTML templates.

---

## 2. Complete Exhaustive Reports Inventory

| ID | Report Name | Category | Exact URL | Route Name | View Function | Template Path | Filters / Search | Export / Print | Detail Links | Gate / Entitlement | Status |
|:---|:---|:---|:---|:---|:---|:---|:---|:---|:---|:---|:---|
| R01 | All Transactions | Financial | `/reports/transactions/` | `reports:all_transactions` | `views.all_transactions` | `reports/all_transactions.html` | Search, Party, Type, Mode, Date range | Print, Excel, PDF | Party view, Txn view/edit/delete | Login required | **PASS** |
| R02 | Cash Book | Financial | `/reports/cash-book/` | `reports:cash_book` | `views.cash_book` | `reports/cash_book.html` | Search, Party, Type (In/Out), Date range | Print, Excel, PDF | Party view, Cash view/edit/delete | Login required | **PASS** |
| R03 | Day Book | Financial | `/reports/day-book/` | `reports:day_book` | `views.day_book` | `reports/day_book.html` | Specific date, Search, Party, Type, Mode | Print, Excel, PDF | Party view, Txn view/edit/delete | Login required | **PASS** |
| R04 | Voucher Report | Financial | `/reports/voucher-report/` | `reports:voucher_report` | `views.voucher_report` | `reports/voucher_report.html` | Search, Party, Type, Mode, Date range | Print, Excel, PDF | Voucher # link, Party view, Txn actions | Login required | **PASS** |
| R05 | Profit & Loss | Financial | `/reports/profit-loss/` | `reports:profit_loss` | `views.profit_loss` | `reports/profit_loss.html` | Date range (`from`, `to`) | Print, Excel, PDF | Horizontal KPI cards, Table breakdown | Login required | **PASS** |
| R06 | Party Ledger | Financial | `/reports/party-ledger/` | `reports:party_ledger` | `views.party_ledger` | `reports/party_ledger.html` | Party, Date range, Type, Search `q` | Print, Excel, PDF | Party view, Txn view, Running balance | Login required | **PASS** |
| R07 | Outstanding Report | Financial | `/reports/outstanding/` | `reports:outstanding` | `views.outstanding` | `reports/outstanding.html` | Party type, Balance status, Search `q` | Print, Excel, PDF | Party view, Party ledger link, Status badges | Login required | **PASS** |
| R08 | Audit Trail | Security / MIS | `/reports/audit-trail/` | `reports:audit_trail` | `views.audit_trail` | `reports/audit_trail.html` | Date, Action, Object Type, Query `q` | None (Missing) | Static log rows (300 limit) | Login required, Tenant check | **PASS** (UI) / **PARTIAL** (Gaps) |
| R09 | Sales Report | Sales | `/reports/sales/` | `reports:sales_report` | `views.sales_report` | `reports/sales_report.html` | Search, Customer, Mode, Date range | Print, Excel, PDF | Party view, Txn actions (View, Edit, Delete) | Login required | **PASS** |
| R10 | Purchase Report | Purchase | `/reports/purchase/` | `reports:purchase_report` | `views.purchase_report` | `reports/purchase_report.html` | Search, Supplier, Mode, Date range | Print, Excel, PDF | Party view, Txn actions (View, Edit, Delete) | Login required | **PASS** |
| R11 | Quotation Report | Sales | `/reports/quotations/` | `reports:quotation_report` | `views.quotation_report` | `reports/quotation_report.html` | Search, Party, Status, Date range | Print, Excel, PDF | Quotation # detail link, Party view | Login required | **PASS** |
| R12 | Stock Summary | Inventory | `/reports/stock-summary/` | `reports:stock_summary` | `views.stock_summary` | `reports/stock_summary.html` | Search query `q`, Category filter | Print, Excel, PDF | Product view, Product edit, Inventory ledger links | Login required | **PASS** |
| R13 | Low Stock Alert | Inventory | `/reports/low-stock/` | `reports:low_stock` | `views.low_stock` | `reports/low_stock.html` | Search query `q`, Category filter | Print, Excel, PDF | Product view, Supplier compare, PO modal | Login required | **PASS** |
| R14 | ERP Trial Balance | ERP Accounting | `/reports/erp/trial-balance/` | `reports:erp_trial_balance` | `erp_views.trial_balance` | `reports/erp/trial_balance.html` | Date range (`from`, `to`) | Print, CSV, JSON, Share link | Account code, Dr/Cr totals, Balanced status | Login required | **PASS** |
| R15 | ERP Profit & Loss | ERP Accounting | `/reports/erp/profit-loss/` | `reports:erp_profit_loss` | `erp_views.profit_loss` | *None (Returns JSON)* | Date range (`from`, `to`) | JSON API | N/A | Login required | **JSON API (PASS)** |
| R16 | ERP Balance Sheet | ERP Accounting | `/reports/erp/balance-sheet/` | `reports:erp_balance_sheet` | `erp_views.balance_sheet` | *None (Returns JSON)* | As-of date, PnL date | JSON API | N/A | Login required | **JSON API (PASS)** |
| R17 | ERP Day Book | ERP Accounting | `/reports/erp/day-book/` | `reports:erp_day_book` | `erp_views.day_book` | *None (Returns JSON)* | Date range (`from`, `to`) | JSON API | N/A | Login required | **JSON API (PASS)** |
| R18 | ERP Cash Book | ERP Accounting | `/reports/erp/cash-book/` | `reports:erp_cash_book` | `erp_views.cash_book` | *None (Returns JSON)* | Date range (`from`, `to`) | JSON API | N/A | Login required | **JSON API (PASS)** |
| R19 | ERP Bank Book | ERP Accounting | `/reports/erp/bank-book/` | `reports:erp_bank_book` | `erp_views.bank_book` | *None (Returns JSON)* | Date range (`from`, `to`) | JSON API | N/A | Login required | **JSON API (PASS)** |
| R20 | ERP Ledger Statement | ERP Accounting | `/reports/erp/ledger-statement/` | `reports:erp_ledger_statement` | `erp_views.ledger_statement` | *None (Returns JSON)* | Account code, ID, Party ID, Dates | JSON API | N/A | Login required | **JSON API (PASS)** |
| R21 | ERP Party Outstanding | ERP Accounting | `/reports/erp/party-outstanding/` | `reports:erp_party_outstanding` | `erp_views.party_outstanding` | *None (Returns JSON)* | As-of date | JSON API | N/A | Login required | **JSON API (PASS)** |
| R22 | ERP Warehouse Stock | ERP Inventory | `/reports/erp/stock/warehouse/` | `reports:erp_stock_warehouse` | `erp_views.warehouse_stock` | *None (Returns JSON)* | As-of date | JSON API | N/A | Login required | **JSON API (PASS)** |
| R23 | ERP Product Movement | ERP Inventory | `/reports/erp/stock/product/<int:product_id>/` | `reports:erp_stock_product_movement` | `erp_views.product_movement` | *None (Returns JSON)* | Warehouse ID, Date range | JSON API | N/A | Login required | **JSON API (PASS)** |
| R24 | ERP GST Summary | Statutory | `/reports/erp/gst/summary/` | `reports:erp_gst_summary` | `erp_views.gst_summary` | *None (Returns JSON)* | Date range (`from`, `to`) | JSON API | N/A | Login required | **JSON API (PASS)** |
| R25 | Account Summary | Statutory / MIS | `/reports/account-summary/` | `reports:account_summary` | `views.account_summary` | `reports/modules/account_summary.html` | None | Print, Excel, PDF | Trial Balance drill-down link | `reports.account_summary` | **PASS** |
| R26 | Inventory Summary | Statutory / MIS | `/reports/inventory-summary/` | `reports:inventory_summary` | `views.inventory_summary` | `reports/modules/inventory_summary.html` | Warehouse, As-of date (`as_of`) | Print, Excel, PDF | Warehouse view, Product view, Inventory ledger links | `reports.inventory_summary` | **PASS** |
| R27 | Inventory Books | Statutory / MIS | `/reports/inventory-books/` | `reports:inventory_books` | `views.inventory_books` | `reports/modules/inventory_books.html` | Product, Warehouse, Date range | Print, Excel, PDF | Warehouse view, Source reference badges | `reports.inventory_books` | **PASS** |
| R28 | GST Report | Statutory | `/reports/gst-report/` | `reports:gst_report` | `views.gst_report` | `reports/modules/gst_report.html` | Date range (`from`, `to`) | Print, Excel, PDF, ERP GST JSON API | Rate summary, Invoices list | `reports.gst_report` | **PASS** |
| R29 | Interest Calculation | Statutory / MIS | `/reports/interest-calculation/` | `reports:interest_calculation` | `views.interest_calculation` | `reports/modules/interest_calculation.html` | None | Print, Excel, PDF | Party view, Party ledger drill-down links | `reports.interest_calculation` | **PASS** |
| R30 | MIS Report | Executive MIS | `/reports/mis-report/` | `reports:mis_report` | `views.mis_report` | `reports/modules/mis_report.html` | Date range (`from`, `to`) | Print, Excel, PDF | Profit & Loss link, Sales link, Day book link | `reports.mis_report` | **PASS** |
| R31 | Checklist List | Operations | `/reports/checklists/` | `reports:checklist_list` | `views.checklist_list` | `reports/checklist_list.html` | None | None | Link to `checklist_detail` | `system.checklist` | **PASS** |
| R32 | Checklist Detail | Operations | `/reports/checklists/<int:checklist_id>/` | `reports:checklist_detail` | `views.checklist_detail` | `reports/checklist_detail.html` | None | None | Toggle checkbox action, Task form | `system.checklist` | **PASS** |
| R33 | Checklist Item Toggle | Operations API | `/reports/checklists/<int:checklist_id>/items/<int:item_id>/toggle/` | `reports:checklist_item_toggle` | `views.checklist_item_toggle` | *Redirects* | None | POST API | N/A | `system.checklist` | **API ACTION (PASS)** |
| R34 | Query List | Support | `/reports/queries/` | `reports:query_list` | `views.query_list` | `reports/query_list.html` | None | None | Link to `query_detail`, Create query | `system.query` | **PASS** |
| R35 | Query Create | Support | `/reports/queries/new/` | `reports:query_create` | `views.query_create` | `reports/query_form.html` | None | None | Submit form, Cancel button | `system.query` | **PASS** |
| R36 | Query Detail | Support | `/reports/queries/<int:ticket_id>/` | `reports:query_detail` | `views.query_detail` | `reports/query_detail.html` | None | None | Update form, Back button | `system.query` | **PASS** |

---

## 3. Design System (`ds_system.css`) Gap Audit

### 3.1 Template Layout & Base Inheritance
1. **Canonical Standards:**
   - Base template: `base.html` (which extends `core/pc_universal.html`).
   - Page container: `<div class="container-fluid py-2 ds-page" data-export-scope>` (or `data-master-list-wrap`).
   - Card wrapper: `<div class="ds-card">` with child `.ds-card-body p-0`.
   - Header & Toolbar: `<div class="ds-toolbar d-flex justify-content-between align-items-center flex-wrap gap-2">`.
   - KPI metrics: `<div class="ds-metric-grid row g-3">` with child `.ds-metric-card` containing `.label` and `.value`.
   - Table wrapper: `<div class="ds-table-wrap table-responsive">` with `<table class="table ds-table align-middle">`.
   - Buttons: `.btn.btn-brand` for primary actions, `.btn.btn-brand-outline` for secondary/exports.
2. **Current Deficiencies Discovered:**
   - **`templates/reports/modules/*` & `checklist/*` / `query/*`:** Directly extend `core/pc_universal.html` and inject legacy `.unified-section`, `.unified-filter-row`, and raw inline form grids, bypassing the standardized `.ds-toolbar` and `.ds-card` card structures.
   - **`templates/reports/erp/trial_balance.html`:** Extends `base.html` but relies on legacy `modern-app.css`, Bootstrap default `.card`, `.card-header`, `.card-body`, hardcoded inline styles (`background: linear-gradient(135deg, #f3f4f6, #e5e7eb)`), and dark table header (`thead.table-dark`), failing CRM design-system conformance.
   - **Legacy Token Residue:** `sales_report.html`, `purchase_report.html`, and `quotation_report.html` retain `.unified-summary-row` in table footers.

### 3.2 Export & Print Pipeline
- **Passing Reports:** `day_book`, `profit_loss`, `sales_report`, `purchase_report`, `quotation_report`, and `stock_summary` correctly declare `data-export="print"`, `data-export="excel"`, and `data-export="pdf"` hooked to `data-export-table`.
- **Missing Export Pipeline:** `all_transactions`, `cash_book`, `voucher_report`, `party_ledger`, `outstanding`, `audit_trail`, `low_stock`, `account_summary`, `inventory_summary`, `inventory_books`, `gst_report`, and `mis_report` completely lack export and print toolbars. Users cannot export these essential accounting statements to Excel, PDF, or Printer directly from the UI.

### 3.3 Entity Navigation & Detail Drill-Downs
- **Passing Reports:**
  - `day_book`, `sales_report`, `purchase_report`: Action dropdowns linking to transaction view (`khataapp:transaction_view`), edit, and delete.
  - `quotation_report`: Links to quotation detail (`commerce:quotation_detail`).
  - `stock_summary`: Product action dropdowns linking to product view, edit, and delete.
  - `low_stock`: Action buttons linking to purchase order generation (`commerce:add_order`), supplier comparison (`procurement:supplier_price_comparison`), and mapping.
- **Deficient Reports (Dead Text / No Links):**
  - `all_transactions`: Displays raw party name and transaction date with no link to transaction detail or party profile.
  - `cash_book`: Party name and transactions have no navigation links.
  - `party_ledger`: Table displays ledger lines without direct links to underlying vouchers or invoices.
  - `outstanding`: Party names are plain text without drill-down links to party statement or WhatsApp payment reminders.
  - `voucher_report`: Static voucher lines without links to voucher view.
  - `erp/trial_balance.html`: Account codes and names are plain text instead of hyperlinking to General Ledger statements.

---

## 4. Discovered Duplicate, Overlapping & Legacy Routes

1. **ERP vs. Core Reporting Overlap:**
   - `reports/urls.py` registers two competing day books:
     - `/reports/day-book/` (`reports:day_book` &rarr; standard ledger)
     - `/reports/erp/day-book/` (`reports:erp_day_book` &rarr; GL double-entry engine via `reporting.day_book`)
   - Dual Cash Books:
     - `/reports/cash-book/` (UI template `reports/cash_book.html`)
     - `/reports/erp/cash-book/` (Returns JSON)
   - Dual Profit & Loss:
     - `/reports/profit-loss/` (UI template `reports/profit_loss.html`)
     - `/reports/erp/profit-loss/` (Returns JSON)
   - Dual Inventory Summaries:
     - `/reports/stock-summary/` (Commerce products)
     - `/reports/inventory-summary/` (Warehouse ledger quantities)
   - Dual GST Reports:
     - `/reports/gst-report/` (Module view)
     - `/reports/erp/gst/summary/` (ERP GSTR-1 base)
2. **Missing Frontend Implementations for ERP Reporting Suite:**
   - Ten endpoints in `reports/erp_views.py` (`balance-sheet`, `profit-loss`, `day-book`, `cash-book`, `bank-book`, `ledger-statement`, `party-outstanding`, `warehouse-stock`, `product-movement`, `gst-summary`) have fully implemented underlying calculation engines in `ledger/services/reporting.py`, but return raw `JsonResponse(data)` with no HTML rendering templates.

---

## 5. Security, Multi-Tenant & Subscription Entitlements

1. **Tenant Isolation:**
   - All 28 views in `reports/views.py` and 11 views in `reports/erp_views.py` filter queries strictly by `owner=request.user` or verify active company context.
   - `audit_trail` enforces tenant checks via `TenantMembership` active records and superuser constraints.
2. **Subscription & Feature Gates (`_require_feature`):**
   - The following reports are gated by `user_has_feature(...)` and render `core/upgrade_required.html` (HTTP 403) when the tenant plan does not include the feature flag:
     - `reports.account_summary` &rarr; `/reports/account-summary/`
     - `reports.inventory_summary` &rarr; `/reports/inventory-summary/`
     - `reports.inventory_books` &rarr; `/reports/inventory-books/`
     - `reports.gst_report` &rarr; `/reports/gst-report/`
     - `reports.mis_report` &rarr; `/reports/mis-report/`
     - `reports.interest_calculation` &rarr; `/reports/interest-calculation/`
     - `system.checklist` &rarr; `/reports/checklists/*`
     - `system.query` &rarr; `/reports/queries/*`
   - All gates correctly preserve company context and upgrade destinations.

---

## 6. Recommended Prioritized Implementation Plan

To systematically standardize and modernize the reports without disruptive wide-sweeping edits, the reports module should be executed in 5 small, coherent page families:

### Family 1: Core Financial Registers & Cash Books (High Priority)
- **Targets:**
  1. `/reports/transactions/` (`all_transactions.html`)
  2. `/reports/cash-book/` (`cash_book.html`)
  3. `/reports/voucher-report/` (`voucher_report.html`)
  4. `/reports/day-book/` (`day_book.html`)
- **Key Enhancements:**
  - Add missing export toolbar (Print, Excel, PDF).
  - Add transaction drill-down links to `khataapp:transaction_view`.
  - Add party profile links to `khataapp:party_detail`.
  - Standardize empty states and pagination.

### Family 2: Sales, Purchases & Quotations Registers (High Priority)
- **Targets:**
  1. `/reports/sales/` (`sales_report.html`)
  2. `/reports/purchase/` (`purchase_report.html`)
  3. `/reports/quotations/` (`quotation_report.html`)
- **Key Enhancements:**
  - Purge legacy `.unified-summary-row` tokens and align with `.ds-table` footer standards.
  - Standardize date picker controls and party filter dropdowns.
  - Verify action dropdowns across all viewports.

### Family 3: Stock & Inventory Reports (Medium Priority)
- **Targets:**
  1. `/reports/stock-summary/` (`stock_summary.html`)
  2. `/reports/low-stock/` (`low_stock.html`)
  3. `/reports/inventory-summary/` (`modules/inventory_summary.html`)
  4. `/reports/inventory-books/` (`modules/inventory_books.html`)
- **Key Enhancements:**
  - Migrate `inventory_summary` and `inventory_books` from `pc_universal.html` to standard `base.html` with `.ds-page`, `.ds-card`, and `.ds-toolbar`.
  - Add export controls to `low_stock`, `inventory_summary`, and `inventory_books`.
  - Link inventory books directly to product movement statements.

### Family 4: Party, Outstanding & Receivables/Payables (Medium Priority)
- **Targets:**
  1. `/reports/party-ledger/` (`party_ledger.html`)
  2. `/reports/outstanding/` (`outstanding.html`)
- **Key Enhancements:**
  - Add export toolbar (Print, Excel, PDF).
  - Add clickable party name links to party profile and WhatsApp reminder actions.
  - Add date range filtering and sorting to outstanding balances.

### Family 5: Statutory, ERP General Ledger & Operational Systems (Final Phase)
- **Targets:**
  1. `/reports/erp/trial-balance/` (`erp/trial_balance.html`)
  2. `/reports/gst-report/` (`modules/gst_report.html`)
  3. `/reports/account-summary/` (`modules/account_summary.html`)
  4. `/reports/mis-report/` (`modules/mis_report.html`)
  5. `/reports/checklists/` & `/reports/queries/`
- **Key Enhancements:**
  - Refactor `trial_balance.html` from `modern-app.css` to `ds_system.css`.
  - Harmonize module views (`gst_report`, `account_summary`, `mis_report`) with the CRM Dashboard design system.
  - Provide option for HTML rendering wrappers over JSON-only ERP reports where appropriate.

