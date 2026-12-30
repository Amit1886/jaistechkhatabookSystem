# PHASE 13D-15 — BATCH 2: PAGE DISCOVERY REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-15 — Batch 2  
**Starting Baseline:** Phase 13D-15 Batch 1 (18 Accepted Pages)  
**Date:** November 12, 2026  

---

## 1. Executive Summary

Phase 13D-15 Batch 2 continues ERP-wide full-page localization, targeting core business and financial modules (Transactions, Accounting, Financial Reports, Orders, and Ledger Transfers).

Prior to Batch 2 execution, the Page Registry contained:
- **ACCEPTED:** 18 pages (48.6%)
- **PARTIALLY_LOCALIZED:** 14 pages (37.8%)
- **NOT_AUDITED:** 5 pages (13.5%)
- **Total Registered Pages:** 37

In Batch 2, 6 core business modules were prioritized, audited, remediated, enriched in catalogs, and tested.

---

## 2. Inventory of the 19 Unaccepted Pages

| Page Key | Name | Category | Initial Status | Priority Selection |
|---|---|---|---|---|
| `transactions` | Transactions | Transactions | `PARTIALLY_LOCALIZED` | **Selected for Batch 2** |
| `journal_vouchers` | Journal Vouchers | Ledger | `PARTIALLY_LOCALIZED` | **Selected for Batch 2** |
| `trial_balance` | Trial Balance | Reports | `PARTIALLY_LOCALIZED` | **Selected for Batch 2** |
| `profit_loss` | Profit & Loss | Reports | `PARTIALLY_LOCALIZED` | **Selected for Batch 2** |
| `sales_orders` | Sales Orders | Orders | `PARTIALLY_LOCALIZED` | **Selected for Batch 2** |
| `stock_transfers` | Stock Transfers | Inventory | `PARTIALLY_LOCALIZED` | **Selected for Batch 2** |
| `categories` | Product Categories | Inventory | `PARTIALLY_LOCALIZED` | Deferred to Batch 3 |
| `warehouse_groups` | Warehouse Groups | Inventory | `PARTIALLY_LOCALIZED` | Deferred to Batch 3 |
| `units` | Product Units | Inventory | `PARTIALLY_LOCALIZED` | Deferred to Batch 3 |
| `unit_conversions` | Unit Conversions | Inventory | `PARTIALLY_LOCALIZED` | Deferred to Batch 3 |
| `low_stock` | Low Stock Report | Inventory | `PARTIALLY_LOCALIZED` | Deferred to Batch 3 |
| `pos_billing` | POS Quick Billing | Billing | `PARTIALLY_LOCALIZED` | Deferred to Batch 3 |
| `self_checkout` | Kiosk Self-Checkout | Billing | `PARTIALLY_LOCALIZED` | Deferred to Batch 3 |
| `portal_manage_customers`| Manage Portal Customers | CRM | `PARTIALLY_LOCALIZED` | Deferred to Batch 3 |
| `client_portal_home` | Client Portal Home | Portal | `NOT_AUDITED` | Deferred to Batch 4 |
| `client_portal_invoices` | Client Portal Invoices | Portal | `NOT_AUDITED` | Deferred to Batch 4 |
| `ecc_dashboard` | Enterprise Control Center | Enterprise | `NOT_AUDITED` | Deferred to Batch 4 |
| `vendor_dashboard` | Vendor Portal | Enterprise | `NOT_AUDITED` | Deferred to Batch 4 |
| `content_studio_dashboard`| Content Studio | Marketing | `NOT_AUDITED` | Deferred to Batch 4 |

---

## 3. Detailed Route & Template Mapping for Batch 2 Pages

### 1. `transactions`
- **Canonical URL:** `/app/transactions/`
- **Route Name:** `khataapp:transaction_list`
- **View:** `khataapp.views.transaction_views.transaction_list_view`
- **Templates:**
  - `khataapp/templates/khataapp/transaction_list.html`
  - `khataapp/templates/khataapp/partials/transaction_list_rows.html`
- **Initial Gaps:** English table headers ("Voucher No", "Payment Mode", "Running Balance", "Debit", "Credit"), action buttons ("Export CSV", "Filter"), status pills, and empty state strings.

### 2. `journal_vouchers`
- **Canonical URL:** `/ledger/journal-vouchers/`
- **Route Name:** `ledger:journal_voucher_list`
- **View:** `ledger.views.journal_voucher_list`
- **Templates:**
  - `templates/ledger/journal_voucher_list.html`
- **Initial Gaps:** Header ("Journal Vouchers"), breadcrumb navigation, action button ("New Journal Voucher"), filter labels, table headers ("Voucher Number", "Narration", "Total Amount"), modal labels, and status badges.

### 3. `trial_balance`
- **Canonical URL:** `/reports/erp/trial-balance/`
- **Route Name:** `reports:erp_trial_balance`
- **View:** `reports.views.erp_trial_balance`
- **Templates:**
  - `templates/reports/erp/trial_balance.html`
- **Initial Gaps:** Report title ("Trial Balance"), filter bar ("As on Date", "Filter", "Download PDF", "Export Excel"), table columns ("Account Name", "Group", "Opening Debit", "Opening Credit", "Debit", "Credit", "Closing Balance"), and totals footer.

### 4. `profit_loss`
- **Canonical URL:** `/reports/profit-loss/`
- **Route Name:** `reports:profit_loss`
- **View:** `reports.views.profit_loss_report`
- **Templates:**
  - `templates/reports/profit_loss.html`
- **Initial Gaps:** Report header ("Profit & Loss Statement"), date period selector ("From Date", "To Date"), income/expense section headers ("Direct Incomes", "Indirect Incomes", "Gross Profit", "Net Profit"), and summary KPIs.

### 5. `sales_orders`
- **Canonical URL:** `/commerce/orders/sales/`
- **Route Name:** `commerce:sales_order_list`
- **View:** `commerce.views.order_views.sales_order_list`
- **Templates:**
  - `commerce/templates/commerce/sales_order_list.html`
- **Audit Findings:** Template already loaded `{% load i18n %}` and wrapped headers/actions in `{% trans %}`. Audited and confirmed compliant with the Universal Localization Quality Gate.

### 6. `stock_transfers`
- **Canonical URL:** `/ledger/stock-transfers/`
- **Route Name:** `ledger:stock_transfer_list`
- **View:** `ledger.views.stock_transfer_list`
- **Templates:**
  - `templates/ledger/stock_transfer_list.html`
- **Initial Gaps:** Title ("Stock Transfers"), button ("New Stock Transfer"), filter bar ("Source Warehouse", "Destination Warehouse", "Status"), table headers ("Transfer #", "Source", "Destination", "Items Count", "Transfer Date"), and status indicators.

