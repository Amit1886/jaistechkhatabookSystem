# Phase 7A — ERP UI Page Inventory & Structural Audit Report

**Repository:** `jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**Total Templates Discovered:** 1050  

## 1. Architectural Portal & Base Shell Distribution

| Base Shell / Extends Template | Template Count | Portal / Architectural Context |
| :--- | :--- | :--- |
| `base.html` | 355 | Core ERP Global Master Shell |
| `None (Root/Partial)` | 233 | Partials / Modals / AJAX Fragments |
| `storefront/vendor_admin_shell.html` | 88 | Multi-Tenant Vendor Portal |
| `accounts/base.html` | 57 | Domain Module Sub-Shell |
| `core/pc_universal.html` | 44 | Domain Module Sub-Shell |
| `portal/base_portal.html` | 39 | Customer / Supplier Self-Service Portal |
| `core/base_ui.html` | 32 | Domain Module Sub-Shell |
| `printer/_base_print.html` | 24 | Domain Module Sub-Shell |
| `storefront/store_shell.html` | 22 | Domain Module Sub-Shell |
| `central_engine/layout.html` | 22 | Domain Module Sub-Shell |
| `enterprise_control_center/admin/base.html` | 21 | Enterprise Control Center (ECC) |
| `demo_center/base.html` | 20 | Domain Module Sub-Shell |
| `commerce/base.html` | 18 | Domain Module Sub-Shell |
| `content_studio/base.html` | 18 | Content & Video Studio |
| `billing/base.html` | 14 | Domain Module Sub-Shell |
| `core/bulk_upload_base.html` | 10 | Domain Module Sub-Shell |
| `admin/base_site.html` | 8 | Domain Module Sub-Shell |
| `admin/change_list.html` | 7 | Domain Module Sub-Shell |
| `accounts/auth_base.html` | 6 | Domain Module Sub-Shell |
| `socialaccount/base_entrance.html` | 4 | Domain Module Sub-Shell |

## 2. Module Distribution & Design System Integration

| Module | Total Templates | Tables | Forms | Uses `ds-card` | Uses `action-icon` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `archive` | 408 | 180 | 210 | 0 | 0 |
| `commerce` | 93 | 44 | 48 | 31 | 10 |
| `artifacts` | 82 | 60 | 70 | 66 | 0 |
| `storefront` | 65 | 25 | 48 | 4 | 0 |
| `enterprise_control_center` | 45 | 4 | 1 | 2 | 0 |
| `accounts` | 32 | 13 | 20 | 7 | 0 |
| `reports` | 27 | 23 | 23 | 27 | 13 |
| `khataapp` | 25 | 7 | 16 | 7 | 2 |
| `portal` | 24 | 16 | 9 | 12 | 0 |
| `billing` | 21 | 5 | 8 | 4 | 0 |
| `content_studio` | 18 | 2 | 11 | 0 | 0 |
| `core` | 18 | 1 | 4 | 1 | 0 |
| `crm` | 15 | 10 | 12 | 1 | 0 |
| `central_engine` | 13 | 6 | 5 | 0 | 0 |
| `printer` | 13 | 10 | 0 | 0 | 0 |
| `company` | 12 | 5 | 11 | 12 | 0 |
| `addons` | 11 | 0 | 2 | 0 | 0 |
| `admin` | 11 | 2 | 2 | 0 | 0 |
| `ledger` | 11 | 11 | 7 | 6 | 1 |
| `core_settings` | 10 | 2 | 5 | 3 | 0 |
| `digital_card` | 9 | 1 | 3 | 0 | 0 |
| `smart_khata` | 9 | 8 | 7 | 6 | 0 |
| `smart_bi` | 8 | 4 | 5 | 0 | 0 |
| `whatsapp` | 8 | 4 | 6 | 1 | 0 |
| `smart_dashboard` | 6 | 2 | 3 | 0 | 0 |
| `whatsapp_gateway` | 6 | 0 | 0 | 0 | 0 |
| `marketing` | 5 | 2 | 5 | 0 | 0 |
| `procurement` | 5 | 3 | 5 | 2 | 0 |
| `pos` | 5 | 4 | 4 | 0 | 0 |
| `flutter_offline_billing_app` | 3 | 0 | 0 | 0 | 0 |
| `socialaccount` | 3 | 0 | 1 | 0 | 0 |
| `validation` | 3 | 1 | 1 | 1 | 0 |
| `ai_insights` | 2 | 1 | 0 | 2 | 0 |
| `auto_discount` | 2 | 1 | 1 | 0 | 0 |
| `chatbot` | 2 | 0 | 0 | 0 | 0 |
| `frontend` | 2 | 0 | 0 | 0 | 0 |
| `selfcheckout` | 2 | 0 | 1 | 0 | 0 |
| `root_templates` | 2 | 1 | 0 | 0 | 0 |
| `dashboard` | 2 | 0 | 0 | 0 | 0 |
| `video_studio` | 2 | 0 | 1 | 0 | 0 |
| `voice` | 2 | 1 | 0 | 2 | 0 |
| `ai_ocr` | 1 | 1 | 1 | 0 | 0 |
| `bank_import` | 1 | 1 | 0 | 0 | 0 |
| `distribution` | 1 | 0 | 0 | 0 | 0 |
| `django_billing_integration` | 1 | 1 | 1 | 0 | 0 |
| `sms_center` | 1 | 1 | 1 | 1 | 0 |
| `analytics` | 1 | 0 | 1 | 0 | 0 |
| `web_intelligence` | 1 | 0 | 1 | 0 | 0 |
| `wallet` | 1 | 1 | 1 | 1 | 0 |

## 3. Discovered UI Consistency Patterns & Inconsistencies

### A. Reusable Standard Foundations (Verified Healthy)
1. **Global Master Shell (`templates/base.html`):** Houses the universal sidebar navigation, topbar with profile, language switcher, and global notifications.
2. **Design System Foundation (`static/css/ds_system.css`):** Provides `.ds-page`, `.ds-card`, `.btn-brand`, `.action-icon-group`, and `.action-icon-btn`.
3. **Icon Action Standardization:** 100% of core transactions, commerce, party lists, inventory masters, and 12 report listings have been unified to use `.action-icon-group` and `.action-icon-btn`.

### B. Portals & Separate Shell Architecture (Preserved)
- **Enterprise Control Center:** Uses `enterprise_control_center/admin/base.html` (Dedicated enterprise admin shell).
- **Client/Customer/Supplier Portal:** Uses `portal/base_portal.html` (Isolated authentication & access boundary).
- **Vendor Storefront Portal:** Uses `storefront/vendor_admin_shell.html` (Multi-tenant vendor administration).
- **Content & Video Studio:** Uses `content_studio/base.html` (Dedicated full-screen studio layout).

### C. Specific Inconsistencies Identified for Phase 7 Standardization
1. **CRM List Templates (`crm/templates/crm/*.html`):** Some legacy CRM lists (leads, deals, pipelines) still use dropdown button menus for row actions instead of the standardized `.action-icon-group`.
2. **Expense & Accounts Listings (`accounts/templates/accounts/expense_list.html`):** Row actions use inline text buttons (`btn-sm btn-outline-info`) rather than the compact 32x32 `.action-icon-btn` standard.
3. **Billing Management Lists (`billing/templates/billing/users_list.html`):** Action buttons have minor spacing discrepancies.
4. **Company Payment Gateways (`templates/company/payment_gateways/list.html`):** Table actions can be streamlined with `.action-icon-group`.