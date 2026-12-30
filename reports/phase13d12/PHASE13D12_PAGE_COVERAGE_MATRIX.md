# PHASE 13D-12: PAGE-LEVEL LOCALIZATION COVERAGE MATRIX

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 13D-12 — Universal Full-Page Localization Completion  
**Date:** 2026-11-11  

---

## 1. Page-Level Element Requirement Inventory

For every user-facing portal and module, the following 16 UI elements are required to reflect the active language (`en`, `hi`, `mr`, `gu`):

| # | UI Element Type | Required Localization | Implementation Mechanism |
|---|---|---|---|
| 1 | **Page Title** (`<title>` & breadcrumb) | **Yes** | `{% trans %}` in template header & breadcrumb block |
| 2 | **Breadcrumbs** | **Yes** | `{% trans %}` in `<ol class="breadcrumb">` items |
| 3 | **Section Headings** (`<h1>`–`<h3>`) | **Yes** | `{% trans %}` in toolbar/card headers |
| 4 | **Buttons & Actions** | **Yes** | `{% trans %}` on action links, toolbars, submit buttons |
| 5 | **Form Labels** | **Yes** | `{% trans %}` or Django Form `label = _(...)` |
| 6 | **Placeholders** | **Yes** | `placeholder="{% trans '...' %}"` on inputs |
| 7 | **Table Headings** (`<th>`) | **Yes** | `{% trans %}` on table column headers |
| 8 | **Filters & Dropdown Options** | **Yes** | `{% trans %}` on `<option>` tags and filter pills |
| 9 | **Tabs & Pills** | **Yes** | `{% trans %}` on navigation tabs and toggle buttons |
| 10| **Modal Titles & Content** | **Yes** | `{% trans %}` in modal templates + `django.gettext()` in JS |
| 11| **Tooltips & Aria Labels** | **Yes** | `title="{% trans '...' %}"` / `aria-label="{% trans '...' %}"` |
| 12| **Validation Messages** | **Yes** | Localized backend exception handler & form errors |
| 13| **Empty States** | **Yes** | `{% trans %}` on `{% empty %}` table rows & empty state cards |
| 14| **Notifications & Toasts** | **Yes** | `titleForType()` via `django.gettext()` in `base_ui.html` |
| 15| **Pagination Controls** | **Yes** | `{% trans %}` in `ajax_pagination.html` (`First`, `Prev`, `Next`, `Last`) |
| 16| **Dynamic Subtitles** | **Yes** | `django.gettext()` in `global_page_header.js` |

---

## 2. Portal & Module Coverage Matrix

| Portal / Module | Primary Route | Sidebar Status | Page Heading Status | Form / Table Status | Modal / Dynamic Status | Overall Status |
|---|---|---|---|---|---|---|
| **Core Dashboard** | `/` (`accounts:role_dashboard`) | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Sales & Invoicing** | `/commerce/invoices/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Orders & Dispatch** | `/commerce/orders/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Payments** | `/commerce/payments/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Quotations** | `/commerce/quotations/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Inventory & Products**| `/commerce/products/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Warehouses** | `/commerce/warehouses/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Unit Conversions** | `/commerce/units/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Parties & Customers**| `/khata/parties/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **CRM Dashboard** | `/crm/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **CRM Customers** | `/crm/customers/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **CRM Deals & Kanban** | `/crm/deals/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Billing & Plans** | `/billing/history/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Roj Namcha** | `/reports/roj-namcha/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Bank Book** | `/reports/bank-book/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Receipt Report** | `/reports/receipt-report/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **All Transactions** | `/reports/transactions/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **POS & Self Checkout**| `/pos/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Enterprise Control** | `/ecc/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |
| **Settings Center** | `/settings/` | COMPLETE | Target Fix | Target Fix | Target Fix | PARTIALLY COMPLETE |

