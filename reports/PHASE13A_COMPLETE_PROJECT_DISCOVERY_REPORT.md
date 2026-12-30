# PHASE 13A — COMPLETE PROJECT DISCOVERY & AUDIT REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Date:** November 8, 2026  
**Phase:** 13A (Discovery & Architecture Audit Only — Zero Broad Modifications)  
**Status:** COMPLETE & AUDITED

---

## 1. Executive Summary

This comprehensive audit documents the complete backend, frontend, API, security, and portal landscape of JaisTech ERP / Billentra prior to the construction of the Universal QA Architecture (Phase 13B–13H).

### High-Level Statistics
- **Total Installed Django Applications:** 89 applications (Core ERP, Commerce, Accounting, CRM, POS, Content/Video Studio, SaaS Engine, Enterprise Control).
- **Total Database Models:** 654 models across 89 applications.
- **Total URL Patterns:** 6,512 registered URL patterns (5,886 named routes).
- **Total API Routes:** 259 active API endpoints (Django REST Framework + FastAPI integration).
- **Total HTML Templates:** 550 templates across active application namespaces.
- **Frontend Assets:** 86 top-level static CSS stylesheets, 956 static JS files.
- **Existing Test Infrastructure:** 24 dedicated automated test suites in `scripts/`.
- **System Check Status:** `0 issues (0 silenced)` via `manage.py check`.

---

## 2. Backend Application & Data Inventory

### 2.1 Core Application Clusters (89 Apps Total)
1. **Core ERP Foundations:**
   - `core`: Page Registry, Access Policy, Runtime Middleware, System Checks, Base Layouts.
   - `accounts`: User model (AbstractUser), Authentication Backends, Loyalty, Branches.
   - `khataapp`: Ledger accounts, parties, khata transactions, field agents.
   - `commerce`: Products, categories, orders, invoices, payments, warehouses, units.
   - `ledger`: Journal vouchers, stock transfers, payment receipts, accounting ledgers.
   - `billing`: Subscription plans, feature entitlements, billing history.
   - `core_settings`: Company settings, tax settings, desktop releases, printers.
2. **Enterprise & Multi-Tenant Governance:**
   - `saas`: Role templates, permission nodes (86 active nodes), permission graph, APGS evaluator.
   - `enterprise_control`: Dynamic modules, ABAC rules (575 lines), device sessions, audit logs, API registry.
   - `enterprise_control_center`: Superadmin hub, system monitoring, performance metrics.
   - `platform_core`, `platform_saas`, `platform_identity`, `platform_tax`, `platform_reporting`.
3. **Omnichannel & Operations:**
   - `pos`: POS terminals, cash drawers, receipt printing, offline sync.
   - `selfcheckout`: Kiosk checkouts, customer-facing barcode scan sessions.
   - `portal`: Customer and supplier self-service portal, payment links.
   - `storefront`: E-commerce vendor store and public shopping cart.
   - `warehouse`: Storage bins, stock ledger, stock adjustments.
   - `delivery`: Dispatch, riders, order tracking.
   - `procurement`: Purchase orders, vendor quotation comparison.
4. **Growth, CRM & Workspace:**
   - `crm`: Leads, deals, kanban board, follow-ups, pipelines, notes, call logs.
   - `smart_bi`: Business analytics, health score, festival campaigns.
   - `content_studio`: Graphic banners, marketing canvas, design templates.
   - `video_studio`: Video editing timeline, media upload, rendering pipeline.
   - `digital_card`: V-Card generation, digital business profiles.
   - `whatsapp`, `sms_center`, `voice`, `chatbot`: Multi-channel communication suite.
   - `ai_ocr`, `ai_insights`, `ai_engine`: OCR invoice ingestion, automated bookkeeping advice.

### 2.2 Models & Schema Architecture
- **Total Models:** 654.
- **Key Transactional Models:** `commerce.Invoice` (144 records), `commerce.Payment` (155 records), `khataapp.Transaction` (5 records), `wallet.CentralWallet` (9 records), `commerce.Product` (33 active items).
- **Security & Authorization Models:** `saas.PermissionNode`, `saas.RoleTemplate`, `saas.UserPermissionGraph`, `saas.UserPermissionOverride`, `enterprise_control.ABACRule`, `enterprise_control.APIRegistry`.

---

## 3. Frontend Architecture & Asset Inventory

### 3.1 Design System & CSS Foundation
- **Primary Design System:** `static/css/ds_system.css` — Standardized tokens (`--brand-primary`, `--ds-surface`, `--ds-radius-sm`), `.action-icon-group`, `.action-icon-btn`, and Phase 12 runtime classes (`.is-perm-hidden`, `.is-perm-disabled`).
- **Portal Shells & Base Styling:**
  - `static/css/dashboard.css` & `static/css/sidebar.css`: Responsive desktop/tablet/mobile grid.
  - `static/css/unified-theme.css` & `static/css/master_ui_system.css`: Harmonized component cards, buttons, badges.
  - `static/css/calendar.css`: Scoped 100% full-width layout for `/dashboard/calendar/`.
  - `static/css/rtl_foundation.css`: Bidirectional RTL support.

### 3.2 JavaScript Architecture
- **Universal Permission Runtime:** `static/js/universal_permission_runtime.js` (`window.BillentraPermissions`) with reactive DOM traversal and API refresh.
- **Core UI Enhancements:** `static/js/dashboard.js`, `static/js/sidebar.js`, `static/js/global_page_header.js`, `static/js/confirm_modal.js`, `static/js/prevent_double_actions.js`, `static/js/select2_init.js`.

---

## 4. Portal Shell Inventory & Boundaries

Strict multi-portal shell isolation is preserved across all interfaces:

| Portal | URL Route Prefix | Approved Base Shell Template | Purpose / Target Audience |
| :--- | :--- | :--- | :--- |
| **Core ERP** | `/`, `/commerce/`, `/company/`, `/reports/` | `base.html` -> `accounts/base.html` -> `core/base_ui.html` | Authenticated tenant operators, accountants, staff |
| **Enterprise Control Center** | `/enterprise_control_center/` | `enterprise_control_center/admin/base.html` | Platform administrators, SaaS managers |
| **Superadmin Portal** | `/superadmin/` | `jazzmin/page.html` | Django system admin, model maintenance |
| **Customer/Supplier Portal**| `/portal/` | `portal/base_portal.html` | External customers & vendors |
| **Vendor Storefront** | `/store/demo/vendor/` | `storefront/vendor_admin_shell.html` | Marketplace sellers & catalog managers |
| **Content Studio** | `/content_studio/` | `content_studio/base.html` | Marketing graphic creation |
| **Specialized / Kiosk** | `/pos/`, `/selfcheckout/` | `core/base_ui.html` (no sidebar) | POS cashier counters & customer self-checkout |

---

## 5. Security & Authorization Architecture

1. **Authentication:**
   - Multi-backend authentication (`accounts.backends.EmailBackend`, `accounts.backends.SafeAllauthAuthenticationBackend`, Django `ModelBackend`).
   - Disambiguated case-insensitive usernames (`admin` vs `Admin_RCS`).
   - Inactive user lockout strictly enforced.
2. **Unified Authorization Policy (`core/access_policy.py`):**
   - Layer 1: Superuser / staff administrative privilege.
   - Layer 2: Django model permissions (`perm:app.codename`).
   - Layer 3: APGS granular role-based evaluation (`saas.utils.apgs.apgs_decision`).
   - Layer 4: ABAC contextual attribute constraints (`enterprise_control.abac_service.get_effective_abac_decision`).
   - Layer 5: Plan feature entitlements (`billing.services.user_has_feature`).
3. **Runtime Protection:**
   - `core/middleware.py`: `PageRuntimeEnforcementMiddleware` blocks direct URL requests to registered pages if unauthorized.
   - `core/middleware.py`: `enforce_action_permission()` isolates mutation rights from view rights.
   - Cache invalidation: Version tokens (`_get_version`, `_bump_version`) instantly invalidate permissions across threads.

---

## 6. Existing Automated Test Framework & Baseline

### Automated Test Suites in `scripts/`:
- `scripts/test_phase11_compliance_security.py`: 7-step security & compliance regression suite.
- `scripts/test_phase12_full_stack_architecture.py`: 8-step full-stack permission-to-UI verification suite.
- `scripts/step53_financial_audit.py`: Read-only financial integrity audit (144 invoices, 155 payments, 9 wallets).
- `scripts/test_gateway_suite.py`: Multi-payment gateway simulation.
- `scripts/test_rendered_reports.py`: PDF and report template rendering verification.

---

## 7. QA Architecture Gaps & Recommended Implementation Sequence

### Identified Gaps:
1. **Automated API Security Matrix (Phase 13D):**
   - Need an automated runner probing all 259 API endpoints across 4 test personas: Anonymous, Authenticated-Unauthorized, Authorized, and Cross-Tenant Tampering.
2. **E2E Workflow Testing (Phase 13E):**
   - Need end-to-end integration tests validating multi-step transactional flows (Sales cycle, Stock adjustment, CRM to Invoice) in isolated test environments without mutating production baseline records.
3. **Automated Responsive UI & Visual Regression (Phase 13F):**
   - Need automated viewport boundary tests (1920px down to 360px) checking for container overflow and calendar ratio `>= 0.98`.
4. **Centralized Universal QA Dashboard (Phase 13H):**
   - Need a read-only administrative dashboard consolidating test results, system health metrics, API statuses, and financial reconciliation.

---

## 8. Recommended Implementation Sequence (Phase 13B → 13H)

1. **Phase 13B:** Backend QA Engine — Automated system checks, model constraint validations, broken reverse URL scanner, and transaction rollback verifiers.
2. **Phase 13C:** Frontend QA Engine — Automated template syntax checks, missing static asset detectors, DOM permission bindings verification, and responsive geometry audits.
3. **Phase 13D:** API Quality & Security Suite — Probing all core APIs against the 4 authorization matrices and cross-tenant ID tampering checks.
4. **Phase 13E:** E2E Functional Testing — Multi-step workflow simulation (Sales, Inventory, CRM, Permissions) with zero financial mutation.
5. **Phase 13F:** Responsive UI & Visual Regression — Automated geometry verification across 7 viewports.
6. **Phase 13G:** Database & Financial Integrity — Read-only reconciliation comparing historical baseline with post-test database state.
7. **Phase 13H:** Universal QA Dashboard & Release Gates — Read-only dashboard view in administrative portal summarizing system quality metrics and release readiness gates.

