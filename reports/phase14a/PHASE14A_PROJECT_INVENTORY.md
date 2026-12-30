# PHASE 14A-1: PROJECT INVENTORY & SYSTEM TOPOLOGY REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14A — Complete ERP Discovery & Production Readiness Audit  
**Mode:** Strict Read-Only Audit  
**Date of Inspection:** November 11, 2026  

---

## 1. System Scale & Metrics Summary

The automated discovery inspection scanned the complete Billentra application codebase, settings, database schema, URL routing trees, and template directories.

| Metric | Measured Value | Verification Source | Status |
|---|---|---|---|
| **Django Framework Version** | `5.2.5` | `django.get_version()` | Active |
| **Total Registered Django Apps** | **89 Apps** | `django.apps.apps.get_app_configs()` | Verified |
| **Total Registered ORM Models** | **656 Models** | `app.get_models()` across all apps | Verified |
| **Total URL Routing Endpoints** | **6,545 Routes** | `django.urls.get_resolver().url_patterns` | Verified |
| **Discovered HTML/Template Files** | **969 Templates** | Walk of `templates/` across apps | Verified |
| **Active Python Test Files** | **110+ Test Files** | Local test discovery & verification suites | Verified |
| **Active Database Engine** | SQLite3 (Local dev/staging) | `settings.DATABASES['default']` | Active |
| **Active Multilingual Locales** | 4 (`en`, `hi`, `mr`, `gu`) | `core_settings.language_registry` | Verified |

---

## 2. Architectural Blueprint & App Categorization

Billentra's 89 apps are structured across several strategic architectural layers:

### 2.1 Enterprise Platform & Core Infrastructure (Modular Apps)
Located under `apps/platform/*`:
- `platform_identity` (`apps.platform.identity`): 17 models — Multi-tenant engine, tenant organizations, user memberships, role bindings, user profiles.
- `platform_workforce` (`apps.platform.workforce`): 65 models — HRMS, workforce scheduling, employee records, attendance, payroll records, permissions.
- `platform_core` (`apps.platform.core`): 34 models — Core enterprise entities, audit logging, system settings, global configurations.
- `platform_saas` (`apps.platform.saas_ecosystem`): 16 models — SaaS subscriptions, licensing, quota tracking, billing plans.
- `platform_tax` (`apps.platform.tax_compliance`): 10 models — Statutory Indian GST compliance, HSN/SAC codes, tax rates, GST returns.
- `platform_reporting` (`apps.platform.reporting`): 7 models — Enterprise data warehouse reporting, BI aggregations.

### 2.2 Core Commerce, Sales, Purchasing & Inventory
- `commerce`: 29 models — Quotations, Sales Orders, Commercial Invoices, Payments, Warehouse Management, Categories, Unit Conversions.
- `inventory_core`: Core product catalog and inventory balances.
- `pos`: 6 models — Point of Sale terminal sessions, counter registers, fast barcode checkout, receipt logs.
- `selfcheckout`: Kiosk checkout workflows, consumer self-service orders.
- `storefront`: 16 models — E-commerce vendor catalog, online storefront, customer cart, public checkout.

### 2.3 Financial Accounting & Double-Entry Ledger
- `khataapp`: 28 models — Party ledgers, traditional Indian Khata credit/debit records, customer accounts.
- `ledger`: 11 models — Double-entry chart of accounts, journal entries, ledger accounts, financial vouchers.
- `wallet`: 5 models — Central wallet balance, wallet transactions, top-ups, usage deductions (SMS/WhatsApp/RCS).
- `payments`: 5 models — Payment gateway integrations (Razorpay, Cashfree, UPI), webhooks, transaction tracking.
- `reports`: 5 models — Core financial reports: Roj Namcha (Day Book), Sales Register, Purchase Register, Party Ledger, Bank Book, Trial Balance, Scheduled report delivery.

### 2.4 CRM & Customer Communications
- `crm`: 10 models — Customer 360, lead pipelines, interaction logs, customer notes, call logs.
- `leads`: Lead acquisition, source tracking, pipeline stages.
- `whatsapp`: Hub architecture, WhatsApp Cloud API, OpenWA gateway, campaign dispatch, inbound chatbot pipelines.
- `sms_center`: SMS gateways, DLT templates, bulk SMS campaigns, wallet-linked billing.
- `chatbot`: Visual flow builder, conversational AI triggers, intent handling.

### 2.5 Creative Studios & Media Tools
- `content_studio`: 7 models — Brand kits, graphic templates, banner generation, design presets.
- `video_studio`: 5 models — Automated promo video generation, video asset library, storyboard engine.
- `digital_card`: Digital visiting card templates, NFC vCard generation, contact sharing.

### 2.6 Localization & Regional Engines
- `core_settings`: Universal language registry, locale middleware, translation factory, regional formatting engine, PDF Unicode engine, system settings.

---

## 3. Top-Level URL Routing Topology

The 6,545 URL routes are routed through centralized entrypoints in `khatapro/urls.py`:

- `/accounts/`: Authentication, profile management, password resets, onboarding.
- `/superadmin/`: Platform-level super administrator control center.
- `/enterprise_control_center/`: Enterprise operations, system status, module management.
- `/billing/`: Subscription plan management, licensing, user tier control.
- `/crm/`: Customer 360, customer relationship management, leads.
- `/commerce/`: Invoicing, quotations, orders, inventory products, warehouse groups.
- `/pos/`: Retail Point of Sale and `/pos/self-checkout/` customer kiosk.
- `/ledger/` & `/reports/`: Double-entry accounting, financial statements, statutory tax reporting.
- `/store/`: Public and vendor storefronts.
- `/studio/` & `/video-studio/`: Media creation pipelines.
- `/settings/`: Organization settings, multilingual preferences, API configurations.
- `/api/`: High-density REST endpoints (81 root prefixes) for mobile, desktop, and frontend SPA components.

---

## 4. Assessment

The project inventory confirms a very large, comprehensive enterprise ERP system. The codebase has evolved from a traditional lightweight khata tool into an enterprise-grade multi-tenant platform with both legacy monolith apps (`khataapp`, `commerce`) and modern modular enterprise packages (`apps.platform.*`).

