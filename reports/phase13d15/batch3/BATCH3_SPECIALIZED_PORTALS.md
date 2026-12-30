# PHASE 13D-15 — BATCH 3: PRIORITY C SPECIALIZED PORTALS REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-15 — Batch 3  
**Modules:** Client Portal Home & Invoices, Enterprise Control Center (ECC), Content Studio, Vendor Dashboard  
**Date:** November 12, 2026  

---

## 1. Overview

Priority C remediated all specialized enterprise, external portal, and studio interfaces. These pages represent standalone portal shells (`portal/base_portal.html`, `enterprise_control_center/admin/base.html`, `storefront/vendor_admin_shell.html`, `content_studio/base.html`), each operating within independent authorization boundaries (clients, vendors, staff, and marketing operators).

---

## 2. Remediated Templates

### 1. `client_portal_home` (`portal/templates/portal/customer_dashboard.html`)
- Added `{% load i18n %}`.
- Localized title: "Customer Portal Dashboard", "Overview of orders, invoices, payments, and support".
- Localized toolbar buttons: "Shop Products", "View Invoices", "Support Chat", "My Profile".
- Localized KPI metric cards:
  - "Total Orders", "View All Orders", "Orders Restricted".
  - "Outstanding Balance", "Review Invoices", "Invoices Restricted".
  - "Payment History", "Payment Records", "Payments Restricted".
  - "Support Chat", "Open Chat Hub".
- Localized detail tables:
  - Recent Orders: "Order #", "Status", "Amount", "Date", "Action", "View All".
  - Recent Invoices: "Invoice #", "Status", "Amount", "Actions", "View All".
  - Recent Payments: "Payment ID", "Invoice", "Payment Mode", "Amount", "Date".

### 2. `client_portal_invoices` (`portal/templates/portal/invoice_list.html`)
- Added `{% load i18n %}`.
- Localized toolbar: "Invoices", "Your account billing history and payment vouchers", "Dashboard".
- Localized table headers: "Invoice", "Status", "Amount", "Date", "Action".
- Localized status badges: "Paid", "Unpaid".
- Localized row actions: "View Invoice", "Download PDF".
- Localized empty state: "No invoices found for your account."

### 3. `ecc_dashboard` (`templates/enterprise_control_center/admin/dashboard_hub.html`)
- Added `{% load i18n %}`.
- Localized breadcrumbs: "Dashboard", "Enterprise Control Center".
- Localized toolbar: "Enterprise Dashboard Hub", "Multi-unit pipeline tracking, executive deals overview, and customer portfolios.", "Pipelines", "All Deals", "Customers".
- Localized KPI metric cards:
  - "Active Pipelines", "View pipelines".
  - "Total Deals", "View deals register".
  - "Pipeline Value", "Weighted opportunities".
  - "Enterprise Customers", "Customer profiles".
- Localized operational sections:
  - Active Pipelines: "Active Pipelines", "All Pipelines", "View Pipeline", "No active pipelines configured."
  - Recent Opportunities & Deals: "Recent Opportunities & Deals", "Deals Kanban", "Deal Title", "Pipeline / Stage", "Value", "Action", "View Deals", "No deals recorded in this portfolio."
  - Key Enterprise Customers: "Key Enterprise Customer Accounts", "View All Customers", "Customer Name / User", "Email", "Linked Party", "Action", "Customer Details", "No customer profiles available."

### 4. `content_studio_dashboard` (`content_studio/templates/content_studio/dashboard.html`)
- Added `{% load i18n %}`.
- Localized titles: "Dashboard", "Studio Dashboard", "JaisTech AI Marketing Studio".
- Localized hero banner: "Create campaign-ready designs in minutes.", "Start with a smart format, an existing template, or product information.", "Create design".
- Localized KPI cards: "My designs", "Marked published", "Brand kits", "Available templates".
- Localized section headings: "Start with a format", "Each option opens the same editor at the right canvas size.", "Recent designs", "Continue where you left off.", "View all".
- Localized empty state: "Your canvas is ready", "Create your first design or use an existing template.", "Create design", "Browse templates".

### 5. `vendor_dashboard` (`storefront/templates/storefront/vendor_dashboard.html`)
- Added `{% load i18n %}`.
- Localized toolbar: "Overview", "Performance", "Orders, payments, shipping & inventory at a glance.", "Products", "Orders", "Coupons & Offers", "30D Paid CSV", "Refresh", "View Store".
- Localized KPI carousel:
  - "Sales (Today)", "Paid orders".
  - "Sales (7 Days)", "Last 7 days".
  - "Sales (30 Days)", "Paid orders".
  - "Avg order value (30D)", "All-time paid".
  - "Pending orders", "Needs action".
  - "Ready to ship", "Accepted, no shipment".
  - "Low stock", "Below threshold".
  - "Shipping in transit", "Delivered".
  - "Integrations health", "Payment", "Payment: Not set", "Shiprocket: Connected", "Shiprocket: Not configured", "Tip: Configure providers per vendor to enable live shipping & payments.", "Ship accepted orders".
  - "Payment health", "Unpaid", "Initiated", "Failed", "Reduce failures by validating gateway keys & webhook URLs.", "See failed payments".
  - "Previous", "Next", "Slide 1", "Slide 2", "Slide 3".
- Localized trend charts: "Performance (Last 14 days)", "Revenue", "Paid only", "Orders", "Count", "Revenue trend", "Orders trend".
- Localized shipping snapshot: "Shipping snapshot", "Created", "Pickup", "In transit", "Delivered", "Failed".
- Localized product rankings: "Top products", "sold", "No sales yet.".
- Localized action center & tables: "Action center", "Pending", "Open", "Accept", "No pending orders right now.", "Recent activity", "Orders", "No activity yet.", "Recent orders", "View all", "Status", "Payment", "Shipping", "Total", "Not created", "Create", "No orders yet.".

---

## 3. Tenant & Permission Isolation Verification

- Client portal sessions authenticate against `PortalUser` models with `portal_perms` checks.
- Enterprise Control Center enforces staff-only access (`staff_only=True`).
- Vendor Storefront scopes querysets strictly to the active `vendor` extracted from the route subdomain.
- Language switching remains completely isolated per user session through standard Django cookie negotiation.

