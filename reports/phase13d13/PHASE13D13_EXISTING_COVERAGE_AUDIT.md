# PHASE 13D-13 — COMPLETE ERP MULTILINGUAL LOCALIZATION AUDIT: EXISTING COVERAGE AUDIT
**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Execution Date:** 2026-11-11  
**Mode:** READ-ONLY COMPREHENSIVE DISCOVERY & AUDIT  

---

## 1. Executive Summary

An exhaustive scan of the JaisTech ERP / Billentra repository was performed to establish ground truth on template distribution, internationalization (`i18n`) tag coverage, and message catalog status.

Prior informal assessments cited 946 templates without distinguishing legacy archive files, virtual environment artifacts, and real user-facing ERP templates. This audit establishes the precise, empirical baseline across all application modules.

### Key Metrics
- **Total HTML Files Found in Repository:** 1,434
- **Archived / Inactive Files (`archive/`):** 408 (Historical backups, migration recovery scripts, inactive prototypes)
- **Active Codebase HTML Templates:** 1,026
  - **Django ERP Portal & App Templates:** 555
  - **WhatsApp Gateway & Webhook Documentation Templates:** 295
  - **Generated Artifacts & Static Documentation (`artifacts/`):** 82
  - **Audit & Migration Scripts Templates (`scripts/`):** 61
  - **Vue/Frontend Dev Shells (`frontend/`):** 27
  - **Mobile/Offline Shells (`flutter_offline_billing_app/`):** 3
  - **Validation & Test Fixtures (`validation/`):** 3
- **Active Templates Loading `{% load i18n %}`:** 23
- **Active Templates with `{% trans %}` or `{% blocktrans %}` Tags:** 17
- **Total `{% trans %}` / `{% blocktrans %}` Occurrences in Active Templates:** 232

---

## 2. Active Template Breakdown by App / Module

| Module / Directory | Total Templates | Templates with `i18n` | Templates with `trans` | Primary User Interfaces | Localization Status |
|:---|:---:|:---:|:---:|:---|:---|
| **Root Templates (`templates/`)** | 170 | 8 | 6 | `base.html`, `base_ui.html`, `pc_universal.html`, `reports/`, `company/`, `core/` | **Partial** (Base UI & pagination done in 13D-12; core reports missing tags) |
| **Commerce (`commerce/`)** | 93 | 4 | 3 | Invoices, Products, Warehouses, Payments, Orders, Quotations | **Partial** (Invoices done in 13D-12; products, warehouses, payments missing tags) |
| **Storefront (`storefront/`)** | 65 | 0 | 0 | Public vendor catalog, checkout, product details | **Unlocalized** (Public storefront) |
| **Accounts (`accounts/`)** | 32 | 3 | 2 | Login, Profile, Expenses, User Dashboard | **Partial** (Login partially tagged, expenses unlocalized) |
| **Khataapp (`khataapp/`)** | 25 | 0 | 0 | Party List, Khata Transactions, Ledger Statements | **Unlocalized** (High-frequency accounting views) |
| **Enterprise Control Center (`ecc/`)** | 24 | 0 | 0 | Admin Hub, Tenant Management, System Logs | **Unlocalized** (Enterprise admin only) |
| **Portal (`portal/`)** | 24 | 0 | 0 | Customer Self-Service Portal | **Unlocalized** |
| **Billing (`billing/`)** | 21 | 2 | 2 | Plan Selection, Upgrade, Billing History, User Form | **Partial** (Choose plan tagged; history unlocalized) |
| **Content Studio (`content_studio/`)** | 18 | 0 | 0 | Brand Assets, Themes, Design Editor | **Unlocalized** |
| **CRM (`crm/`)** | 15 | 0 | 0 | Customer 360, Deals, Leads, Pipelines, Calls | **Unlocalized** (Core commercial pipeline views) |
| **Addons & Demo Center (`addons/`)** | 11 | 0 | 0 | Demo center launcher, feature toggles | **Unlocalized** |
| **Digital Card (`digital_card/`)** | 9 | 0 | 0 | Digital Visiting Card, VCard Builder | **Unlocalized** |
| **Smart BI / Dashboard (`smart_bi/`, `smart_dashboard/`)** | 14 | 0 | 0 | KPI widgets, Analytics charts | **Unlocalized** |
| **WhatsApp & Marketing (`whatsapp/`, `marketing/`)** | 13 | 0 | 0 | Campaign reports, Broadcast logs, Template manager | **Unlocalized** |
| **Procurement (`procurement/`)** | 5 | 0 | 0 | Purchase orders, Supplier requisitions | **Unlocalized** |
| **AI Insights / OCR / Voice / Chatbot** | 8 | 0 | 0 | OCR dashboard, Voice billing, AI recommendations | **Unlocalized** |
| **SMS Center / Wallet / Bank Import** | 3 | 0 | 0 | Statement import, SMS logs, recharge views | **Unlocalized** |

---

## 3. Analysis of the "Sidebar Translates, Body Remains English" Defect

1. **Root Cause Analysis:**
   - In Phase 13D-12, the multilingual selector (`templates/core/_language_selector.html`) and base UI shell (`templates/core/base_ui.html`) were correctly wired with `javascript-catalog` and standard Django i18n middleware (`core_settings/locale_middleware.py`).
   - The ERP sidebar is generated dynamically via `core/templatetags/enterprise_navigation.py` using `{% trans item.label %}`. As a result, switching language causes the sidebar labels to render in Hindi, Marathi, or Gujarati immediately.
   - However, the child view templates extending `base.html` (e.g., `templates/reports/all_transactions.html`, `commerce/templates/commerce/product_list.html`, `crm/templates/crm/customers_list.html`) lacked `{% load i18n %}` and static text strings were hardcoded in English.
   - Consequently, when users select Hindi or Marathi, the navigation transforms, while the core business content (table headers, filter labels, metric card titles, buttons, modals) remains stubbornly English.

2. **Template Inheritance Hierarchy Verification:**
   ```
   templates/core/base_ui.html (Loads i18n, loads js-catalog, includes language selector)
          ▲
   templates/core/pc_universal.html (Universal desktop/mobile card shell)
          ▲
   templates/base.html (Standard ERP layout base)
          ▲
   App Page Templates (e.g., product_list.html, all_transactions.html, customers_list.html)
   ```
   Because `base_ui.html` already includes the language selector, `javascript-catalog`, and sets `lang="{{ current_language }}"` on the `<html>` root, every child template that adds `{% load i18n %}` and wraps UI text with `{% trans "..." %}` immediately and seamlessly participates in the multi-locale rendering pipeline.

---

## 4. Message Catalog Coverage Pre-Remediation

Current active compiled catalog files:
- `locale/hi/LC_MESSAGES/django.po`: 2,690 lines, 893 msgids (Compiled: `django.mo` 70,387 bytes)
- `locale/mr/LC_MESSAGES/django.po`: 1,419 lines, 468 msgids (Compiled: `django.mo` 33,890 bytes)
- `locale/gu/LC_MESSAGES/django.po`: 1,419 lines, 468 msgids (Compiled: `django.mo` 33,829 bytes)
- `locale/en/LC_MESSAGES/django.po`: 32 lines, 7 msgids (Reference default catalog)

### Coverage Evaluation:
- **Hindi (`hi`):** 893 entries provide broad coverage of common ERP navigation and accounting terms. However, specific list headers (`Total Entries`, `Total Credit (In)`, `SKU`, `Warehouse`, `Capacity`, `Quotation List`) are missing from the catalog.
- **Marathi (`mr`) & Gujarati (`gu`):** 468 entries cover primary navigation and basic actions, but lack parity with Hindi for extended transactional views.
- **Action Required:** Enforce exact 1:1 catalog parity across `hi`, `mr`, and `gu` for all strings extracted from the audited ERP pages.

---

## 5. Scope & Remediation Priority (Batches 1–6)

To resolve the defect across the entire core ERP workflow without breaking layout or financial logic, template remediation is structured into six high-impact batches:

1. **Batch 1: Shared Core & Action Components:**
   - `templates/core/includes/document_action_bar.html`
   - `templates/core/includes/messages.html`
   - `templates/core/pc_universal.html`
2. **Batch 2: Reports & Financial Registers:**
   - `templates/reports/all_transactions.html`
   - `templates/reports/roj_namcha.html`
   - `templates/reports/bank_book.html`
   - `templates/reports/receipt_report.html`
3. **Batch 3: Commerce & Inventory Masters:**
   - `commerce/templates/commerce/product_list.html`
   - `commerce/templates/commerce/partials/product_list_rows.html`
   - `commerce/templates/commerce/warehouse_list.html`
   - `commerce/templates/commerce/partials/warehouse_list_rows.html`
4. **Batch 4: Commerce Billing & Quotations:**
   - `commerce/templates/commerce/payment_list.html`
   - `commerce/templates/commerce/partials/payment_list_rows.html`
   - `commerce/templates/commerce/partials/quotation_list_page.html`
   - `commerce/templates/commerce/partials/quotation_list_rows.html`
5. **Batch 5: CRM & Customer Relations:**
   - `crm/templates/crm/customers_list.html`
   - `crm/templates/crm/deals_list.html`
   - `khataapp/templates/khataapp/party_list.html`
6. **Batch 6: Company & Subscription Management:**
   - `billing/templates/billing/history.html`
   - `templates/company/overview.html`

---

## 6. Audit Verification Sign-Off
- **Archive Isolation:** Verified (408 archive templates safely excluded from production scope).
- **Financial Baseline Drift:** Verified 0% change before and during template analysis.
- **Safety Compliance:** No database migrations, no settings mutations, read-only baseline established.

