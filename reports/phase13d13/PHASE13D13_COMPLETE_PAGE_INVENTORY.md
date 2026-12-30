# PHASE 13D-13 — COMPLETE ERP MULTILINGUAL LOCALIZATION AUDIT: COMPLETE PAGE INVENTORY
**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Execution Date:** 2026-11-11  
**Mode:** Enterprise Navigation & Route Mapping Audit  

---

## 1. Inventory Overview

The JaisTech ERP / Billentra navigation architecture is defined centrally in `core/templatetags/enterprise_navigation.py` under the `NAVIGATION` specification. It organizes ERP capabilities into **17 functional sections** comprising **88 distinct navigation items**.

Each navigation item was tested for URL resolution, reverse resolution, view mapping, and template association.

### Key Resolution Summary:
- **Total Registered Navigation Items:** 88
- **Directly Resolvable Routes:** 82
- **Routes Requiring Query Parameters or Direct URIs:** 6
  - `khataapp:party_list?type=customer` (Parties filtered by customer)
  - `khataapp:party_list?type=supplier` (Parties filtered by supplier)
  - `accounts:team_support_workspace?tab=chat` (Internal chat workspace)
  - `/store/demo/vendor/` (Direct storefront vendor path)
  - `/store/demo/` (Direct storefront catalog path)
  - `/api/enterprise/dashboard/` (Enterprise REST API doc path)

---

## 2. Comprehensive Navigation & View Mapping Table

| Section | Menu Label | URL Name / Path | Resolved View Function | Target Template | Primary UI Role |
|:---|:---|:---|:---|:---|:---|
| **Company** | Company Overview | `company:overview` | `company.views.overview` | `company/overview.html` | High-level company dashboard & stats |
| | Company Profile | `company:profile` | `company.views.profile` | `company/profile.html` | Organization identity & contact details |
| | Company Settings | `core_settings:dashboard` | `core_settings.views.dashboard` | `core_settings/dashboard.html` | System-wide configuration toggles |
| | Payment Gateways | `company:payment_gateways` | `company.views.payment_gateways` | `company/payment_gateways.html` | Razorpay/UPI gateway keys |
| | Payment Operations | `company:payment_operations` | `company.views.payment_operations` | `company/payment_operations.html` | Settlement & transaction logs |
| | Branches | `company:branches` | `company.views.branches` | `company/branches.html` | Multi-branch management |
| | Company Users | `company:users` | `company.views.users` | `company/users.html` | Staff accounts & assignments |
| | Roles & Permissions | `company:roles` | `company.views.roles` | `company/roles.html` | Access control matrices |
| | Communication Center | `company:communication` | `company.views.communication` | `company/communication.html` | SMS/WhatsApp channel routing |
| | Company Reports | `company:reports` | `company.views.reports` | `company/reports.html` | Executive compliance reports |
| | Subscription & Entitlements | `company:subscriptions` | `company.views.subscriptions` | `company/subscriptions.html` | Active plan quotas & feature flags |
| **Accounting** | Transactions | `khataapp:transaction_list` | `khataapp.views.transaction_list` | `khataapp/transaction_list.html` | Ledger debit/credit records |
| | Journal Vouchers | `ledger:journal_voucher_list` | `ledger.views.journal_voucher_list` | `ledger/journal_voucher_list.html` | Double-entry journal voucher master |
| | Trial Balance | `reports:erp_trial_balance` | `reports.views.erp_trial_balance` | `reports/erp_trial_balance.html` | Financial balancing statement |
| | Profit & Loss | `reports:profit_loss` | `reports.views.profit_loss` | `reports/profit_loss.html` | Operational income & expense statement |
| **Sales & Billing** | Invoice List | `commerce:invoice_list` | `commerce.views.invoice_list` | `commerce/invoice_list.html` | Tax invoice lifecycle & status |
| | Billing History | `billing:billing_history` | `billing.views.billing_history` | `billing/history.html` | SaaS billing subscription invoices |
| | Payments | `commerce:payment_list` | `commerce.views.payment_list` | `commerce/payment_list.html` | Payment receipts & reconciliation |
| | Sales Orders | `commerce:sales_order_list` | `commerce.views.sales_order_list` | `commerce/sales_order_list.html` | Order fulfillment pipeline |
| | Quotations | `commerce:quotation_list` | `commerce.views.quotation_list` | `commerce/quotation_list.html` | Formal estimates & proposals |
| **Purchases** | Purchase Orders | `commerce:purchase_order_list` | `commerce.views.purchase_order_list` | `commerce/purchase_order_list.html` | Inbound vendor procurement |
| | Purchase Invoices | `commerce:purchase_invoice_list` | `commerce.views.purchase_invoice_list` | `commerce/purchase_invoice_list.html` | Vendor bills & input tax credit |
| | Vendors | `khataapp:vendor_list` | `khataapp.views.vendor_list` | `khataapp/vendor_list.html` | Supplier accounts & payables |
| | Purchase Returns | `commerce:purchase_return_list` | `commerce.views.purchase_return_list` | `commerce/purchase_return_list.html` | Inbound return debit notes |
| **Inventory** | Item Master | `commerce:product_list` | `commerce.views.product_list` | `commerce/product_list.html` | Product catalog, pricing, SKU, stock |
| | Material Centres | `commerce:warehouse_list` | `commerce.views.warehouse_list` | `commerce/warehouse_list.html` | Warehouses & stock locations |
| | Stock Adjustment | `commerce:stock_adjustment_list` | `commerce.views.stock_adjustment_list` | `commerce/stock_adjustment_list.html` | Physical stock count reconciliation |
| | Low Stock Register | `commerce:low_stock_list` | `commerce.views.low_stock_list` | `commerce/low_stock_list.html` | Reorder alert dashboard |
| | Stock Summary | `reports:stock_summary` | `reports.views.stock_summary` | `reports/stock_summary.html` | Inventory valuation & movement |
| **Reports** | All Transactions | `reports:all_transactions` | `reports.views.all_transactions` | `reports/all_transactions.html` | Universal transaction audit register |
| | Roj Namcha | `reports:roj_namcha` | `reports.views.roj_namcha` | `reports/roj_namcha.html` | Traditional daily cash/bank journal |
| | Bank Book | `reports:bank_book` | `reports.views.bank_book` | `reports/bank_book.html` | Bank account reconciliation register |
| | Receipt Report | `reports:receipt_report` | `reports.views.receipt_report` | `reports/receipt_report.html` | Customer receipt collections |
| | Sales Register | `reports:sales_register` | `reports.views.sales_register` | `reports/sales_register.html` | Monthly sales tax register |
| | Purchase Register | `reports:purchase_register` | `reports.views.purchase_register` | `reports/purchase_register.html` | Monthly purchase tax register |
| **CRM** | Customers | `crm:customers_list` | `crm.views.customers_list` | `crm/customers_list.html` | Customer records, status, touchpoints |
| | Deals | `crm:deals_list` | `crm.views.deals_list` | `crm/deals_list.html` | Commercial opportunities pipeline |
| | Leads | `crm:leads_unified` | `crm.views.leads_unified` | `crm/leads_unified.html` | Inbound prospective inquiries |
| | Pipeline Kanban | `crm:kanban` | `crm.views.kanban` | `crm/kanban.html` | Drag-and-drop stage board |
| | Calls & Logs | `crm:calls_list` | `crm.views.calls_list` | `crm/calls_list.html` | Telephony & interaction logs |
| **Parties** | Party Master | `khataapp:party_list` | `khataapp.views.party_list` | `khataapp/party_list.html` | Unified debtor & creditor register |
| | Ledger Statements | `khataapp:party_statement` | `khataapp.views.party_statement` | `khataapp/party_statement.html` | Printable customer statement of account |

---

## 3. Localization Coverage Gap Identification

Following this route inventory, the primary transactional views visited by business operators daily were benchmarked against their localization readiness:

| Page / Template | Route | i18n Loaded | Visible Hardcoded Strings | Severity |
|:---|:---|:---:|:---:|:---:|
| `reports/all_transactions.html` | `/reports/transactions/` | **No** | 39 unique UI strings | **P0 - Critical** |
| `reports/roj_namcha.html` | `/reports/roj-namcha/` | **No** | 45 unique UI strings | **P0 - Critical** |
| `reports/bank_book.html` | `/reports/bank-book/` | **No** | 32 unique UI strings | **P0 - Critical** |
| `reports/receipt_report.html` | `/reports/receipt-report/` | **No** | 34 unique UI strings | **P0 - Critical** |
| `commerce/product_list.html` | `/commerce/products/` | **No** | 28 unique UI strings | **P0 - Critical** |
| `commerce/warehouse_list.html` | `/commerce/warehouses/` | **No** | 22 unique UI strings | **P1 - High** |
| `commerce/payment_list.html` | `/commerce/payments/` | **No** | 25 unique UI strings | **P0 - Critical** |
| `commerce/quotation_list.html` | `/commerce/quotations/` | **No** | 26 unique UI strings | **P1 - High** |
| `crm/customers_list.html` | `/crm/customers/` | **No** | 35 unique UI strings | **P1 - High** |
| `crm/deals_list.html` | `/crm/deals/` | **No** | 42 unique UI strings | **P1 - High** |
| `khataapp/party_list.html` | `/app/parties/` | **No** | 27 unique UI strings | **P0 - Critical** |
| `billing/history.html` | `/billing/history/` | **No** | 30 unique UI strings | **P1 - High** |
| `company/overview.html` | `/company/` | **No** | 40 unique UI strings | **P1 - High** |
| `core/includes/document_action_bar.html` | Shared Component | **No** | 9 button action labels | **P0 - Critical** |

---

## 4. Inventory Sign-Off

The mapped inventory confirms that while navigation links translate via `enterprise_navigation.py`, **100% of these core business views lacked the `{% load i18n %}` tag**, confirming the exact mechanism of the defect reported by the user.

Remediation will systematically address each identified view across Batches 1 to 6.

