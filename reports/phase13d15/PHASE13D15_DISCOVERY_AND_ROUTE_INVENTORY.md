# PHASE 13D-15: REPORT 1 — ERP DISCOVERY & ROUTE INVENTORY

**Phase:** Phase 13D-15 ERP-Wide Localization Remediation & Universal Acceptance  
**Target:** Complete Inventory of ERP URL Routes, User-Facing Pages, and Templates  
**Date:** November 12, 2026  
**Status:** COMPLETE & VERIFIED

---

## 1. Executive Summary

In accordance with Phase 13D-15 discovery directives, an exhaustive inventory of the application's URL configuration, user-facing pages registered in `UniversalPageRegistry` (`core/page_registry.py`), and live template files was conducted.

### Core Metrics:
- **Total Registered Django URL Routes:** 6,545 routes (including parametrized patterns, REST APIs, webhooks, auth endpoints, and internal diagnostic routes).
- **Total Canonical Registered Pages:** 37 pages.
- **Total Live Django Templates Scanned:** 622 templates.
- **Total Primary Frontend Static JavaScript Files Audited:** 44 files.

---

## 2. Categorization of Canonical Pages by Module

The 37 registered pages across the ERP are classified by functional module:

| Module Group | Registered Pages Count | Representative Pages | Default Portal Shell |
|---|---|---|---|
| **Reports & Analytics** | 4 | All Transactions, Roj Namcha, Bank Book, Receipt Report | `base.html` |
| **Company & Settings** | 6 | Overview, Profile, Settings, Payment Gateways, Payment Operations, Users | `base.html` |
| **Accounting & Ledger** | 4 | Transactions, Journal Vouchers, Trial Balance, Profit & Loss | `base.html` |
| **Sales, Billing & Commerce** | 5 | Invoices, Billing History, Payments, Sales Orders, Quotations | `base.html` |
| **Products & Inventory** | 8 | Item Master, Item Group, Warehouses, Warehouse Groups, Units, Unit Conversions, Stock Transfers, Low Stock | `base.html` |
| **POS & Self Checkout** | 2 | POS Billing, Self Checkout Kiosk | `core/base_ui.html` |
| **Customers, CRM & Parties** | 3 | Parties List, CRM Customers, Customer Portal Management | `base.html` |
| **External Client / Supplier Portal** | 2 | Client Portal Home, Client Invoices | `portal/base_portal.html` |
| **Enterprise Control Center (ECC)** | 1 | Enterprise Dashboard Hub | `enterprise_control_center/admin/base.html` |
| **Vendor Storefront** | 1 | Vendor Dashboard | `storefront/vendor_admin_shell.html` |
| **Content Studio** | 1 | Content Studio Dashboard | `content_studio/base.html` |

---

## 3. Discovered Routes vs. User-Facing Pages

It is critical to distinguish between raw Django URL routes (6,545 total), user-facing screen pages (37 canonical pages), and template partials/components (622 templates):
- **Raw URL Routes (6,545):** Includes dynamic CRUD permutations, REST endpoints (`/api/...`), webhook callbacks (`/webhooks/...`), auth flows, and PDF/Excel export endpoints.
- **Canonical Screen Pages (37):** Discrete interactive user interfaces accessed by business users, accounting staff, and managers.
- **Templates (622):** Modular HTML files including email bodies, partial table rows, modals, receipt formats, and document layouts.

