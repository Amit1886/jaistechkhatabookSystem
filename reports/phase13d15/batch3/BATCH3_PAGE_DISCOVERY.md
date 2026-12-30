# PHASE 13D-15 — BATCH 3: PAGE DISCOVERY REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-15 — Batch 3 (Final ERP Pages & Specialized Portals)  
**Starting Baseline:** Phase 13D-15 Batch 2 (24 Accepted Pages)  
**Date:** November 12, 2026  

---

## 1. Executive Summary & Page Reconciliation

Prior to Batch 3 execution, the Page Registry contained:
- **ACCEPTED:** 24 pages (64.9%)
- **PARTIALLY_LOCALIZED:** 8 pages (21.6%)
- **NOT_AUDITED:** 5 pages (13.5%)
- **Total Canonical Pages:** 37

In Batch 3, all remaining 13 canonical application pages were discovered, mapped to their canonical routes, views, templates, and UI components across Priority A (Inventory), Priority B (POS & Customer Workflows), and Priority C (Specialized Portals).

No pages were left unmapped or omitted. Total canonical count is preserved at exactly **37 pages**.

---

## 2. Inventory of the 13 Remaining Pages

| Category / Group | Page Key | Canonical URL | Route Name | View Function / Class | Templates |
|---|---|---|---|---|---|
| **Priority A — Inventory** | `categories` | `/commerce/add-category/` | `commerce:add_category` | `commerce.views.add_category` | `commerce/templates/commerce/add_category.html` |
| | `warehouse_groups` | `/commerce/warehouses/groups/` | `commerce:warehouse_group_list` | `commerce.views.warehouse_group_list` | `commerce/templates/commerce/warehouse_group_list.html` |
| | `units` | `/commerce/inventory/units/` | `commerce:unit_list` | `commerce.views.unit_list` | `commerce/templates/commerce/unit_list.html` |
| | `unit_conversions` | `/commerce/inventory/unit-conversions/` | `commerce:unit_conversion_list` | `commerce.views.unit_conversion_list` | `commerce/templates/commerce/unit_conversion_list.html` |
| | `low_stock` | `/reports/low-stock/` | `reports:low_stock` | `reports.views.low_stock` | `templates/reports/low_stock.html` |
| **Priority B — POS & Customer** | `pos_billing` | `/pos/ui/` | `pos-ui` | `pos.views.POSView` | `templates/pos/terminal.html` |
| | `self_checkout` | `/pos/self-checkout/` | `selfcheckout:kiosk` | `selfcheckout.views.kiosk` | `selfcheckout/templates/selfcheckout/kiosk.html` |
| | `portal_manage_customers` | `/portal/manage/customers/` | `portal:manage_customers` | `portal.views.manage_customers` | `portal/templates/portal/manage_list.html` |
| **Priority C — Specialized Portals** | `client_portal_home` | `/portal/` | `portal:home` | `portal.views.portal_home` | `portal/templates/portal/customer_dashboard.html` |
| | `client_portal_invoices` | `/portal/invoices/` | `portal:invoice_list` | `portal.views.portal_invoice_list` | `portal/templates/portal/invoice_list.html` |
| | `ecc_dashboard` | `/enterprise/enterprise-dashboard-hub` | `enterprise_control_center:dashboard_hub` | `enterprise_control_center.views.dashboard_hub` | `templates/enterprise_control_center/admin/dashboard_hub.html` |
| | `content_studio_dashboard`| `/studio/dashboard` | `content_studio:dashboard` | `content_studio.views.DashboardView` | `content_studio/templates/content_studio/dashboard.html` |
| | `vendor_dashboard` | `/store/demo/vendor/` | `vendor_dashboard` | `storefront.store_views.vendor_dashboard` | `storefront/templates/storefront/vendor_dashboard.html` |

---

## 3. Discovered Localization Gaps

1. **Inventory Templates:** Hardcoded headers, search inputs, modal titles, and empty states in `add_category.html`, `warehouse_group_list.html`, `unit_list.html`, `unit_conversion_list.html`, and `low_stock.html`.
2. **POS & Kiosk:** Touch terminal action buttons (Kiosk, Hardware, Voice, Design, Auto-Add, Shortcuts F1-F8, Price modes) and kiosk self-checkout interactive UI.
3. **Customer & Vendor Portals:** Portal navigation bars, KPI summary cards, invoice list tables, status badges, and action toolbars.
4. **Enterprise & Marketing Hubs:** Multi-unit pipeline tracking headings, Kanban links, deal value summaries, and design studio preset descriptions.

