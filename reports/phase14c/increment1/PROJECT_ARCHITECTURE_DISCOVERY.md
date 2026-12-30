# Phase 14C — Increment 1: Project Architecture Discovery

**Date:** 2026-11-12  
**Repository:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Django Settings Module:** `khatapro.settings`  
**Execution Environment:** Python 3.13.2 / Django 5.x / SQLite3 / Lightweight Deployment Mode  

---

## 1. High-Level Architectural Topology

JaisTech ERP / Billentra is an enterprise-grade multi-tenant ERP built atop Django, supporting hybrid deployments:
- **Cloud/SaaS Enterprise Mode:** Multi-tenant multi-branch isolation, dynamic subscription tiering, Celery/Redis asynchronous queues, REST API, WebSocket/real-time event streaming.
- **Desktop/Edge Lightweight Mode:** SQLite3 local data persistence, synchronous execution fallback (`LIGHTWEIGHT_DEPLOYMENT=True`), offline-first POS and kiosk self-checkout capabilities.

---

## 2. Core Architectural Subsystems

### 2.1 Installed Applications (89 Apps)
The platform is organized into functional application domains:
1. **Platform Foundations & Infrastructure:**
   - `core`, `core_settings`, `accounts`, `users`, `system_mode`, `event_bus`, `realtime`, `notifications`, `performance`
   - Platform extensions: `apps.platform.identity`, `apps.platform.workforce`, `apps.platform.core`, `apps.platform.saas_ecosystem`, `apps.platform.tax_compliance`, `apps.platform.reporting`
2. **Financials & Accounting:**
   - `khataapp` (Traditional double-entry ledger & party management)
   - `ledger` (Enterprise general ledger, journal vouchers, audit trail)
   - `commerce` (Invoices, vouchers, quotations, payments, items)
   - `billing` (Tenant subscription billing & user seat plans)
   - `wallet` (Central prepaid wallet, RCS & SMS credits)
   - `bank_import` (Bank statement parsing & auto-reconciliation)
3. **Inventory, Supply Chain & Logistics:**
   - `products`, `orders`, `procurement`, `warehouse`, `distribution`, `delivery`
4. **Point of Sale & Retail:**
   - `pos` (Retail POS, counter terminal, offline queue sync)
   - `selfcheckout` (Customer kiosk, barcode scanning, instant QR payment)
   - `retail_os`, `printer_config`, `scanner_config`
5. **Customer Relationship Management & Omnichannel Communication:**
   - `crm` (Customer 360, pipelines, deals, activities)
   - `leads`, `marketing`, `digital_card`
   - `whatsapp` (Omnichannel Meta Cloud API & OpenWA Web Gateway hub)
   - `sms_center` (SMS gateway integration & automated SMS triggers)
   - `voice`, `chatbot`
6. **Portals & Multi-Tenancy:**
   - `portal` (Client / customer self-service portal)
   - `storefront` (E-commerce catalog & ordering storefront)
   - `vendors` (Vendor portal & subdomain management)
   - `enterprise_control`, `enterprise_control_center` (Super Admin & Tenant Governance)
   - `saas` (Tenant provisioning, feature switches & subscription enforcement)
7. **Intelligence & Creative Studio:**
   - `content_studio` (Marketing collateral & banner generation)
   - `video_studio` (Dynamic video templating & asset management)
   - `ai_engine`, `ai_insights`, `ai_ocr`, `web_intelligence`, `smart_bi`, `analytics`

### 2.2 Middleware Pipeline (21 Middlewares)
The request-response lifecycle is orchestrated in a strict sequence:
1. `corsheaders.middleware.CorsMiddleware` — Cross-origin protection
2. `django.middleware.security.SecurityMiddleware` — SSL/TLS & HSTS security
3. `django.contrib.sessions.middleware.SessionMiddleware` — Session state
4. `django.middleware.locale.LocaleMiddleware` — Standard Django locale resolution
5. `django.middleware.common.CommonMiddleware` — URL normalization
6. `jaistech_erp.middleware.AdminErrorNotificationMiddleware` — System exception alerts
7. `vendors.middleware.VendorSubdomainMiddleware` — Multi-tenant vendor subdomain routing
8. `saas.middleware.TenantBootstrapMiddleware` — Active tenant context binding
9. `core_settings.rate_limit.RateLimitMiddleware` — API & route DDoS protection
10. `django.middleware.csrf.CsrfViewMiddleware` — Anti-CSRF token verification
11. `django.contrib.auth.middleware.AuthenticationMiddleware` — User authentication
12. `core_settings.locale_middleware.UniversalLocaleMiddleware` — Custom universal multi-locale resolver (EN, HI, MR, GU)
13. `allauth.account.middleware.AccountMiddleware` — Social & SSO account handling
14. `core_settings.jwt_middleware.JWTAuthenticationMiddleware` — Mobile & API JWT token handler
15. `system_mode.middleware.SystemModeMiddleware` — Offline/Online mode switching
16. `django.contrib.messages.middleware.MessageMiddleware` — Flash message framework
17. `django.middleware.clickjacking.XFrameOptionsMiddleware` — Clickjacking protection
18. `core_settings.security_headers.SecurityHeadersMiddleware` — Content-Security-Policy & security headers
19. `khataapp.middleware.RestrictAdminMiddleware` — Admin isolation & permission guard
20. `core_settings.middleware.FeatureGateMiddleware` — SaaS tier feature flags & access control
21. `core.middleware.PageRuntimeEnforcementMiddleware` — Page Registry & canonical route enforcement

### 2.3 Authentication, Authorization & Identity
- **Custom User Model:** `accounts.User` (extending AbstractUser with tenant, role, and branch context)
- **Role-Based & Attribute-Based Access Control:** Handled dynamically via `core/permissions/engine.py` and `core_settings/permissions.py`.
- **Tenant & Branch Isolation:** Enforced at model queryset layer (`TenantManager` / `CompanyScopedModel`), view decorators (`@tenant_required`, `@branch_required`), and middleware level.

### 2.4 Routing Architecture
- **Root URL Configuration:** `khatapro.urls` with 160 top-level path patterns covering all administrative, operational, API (`/api/v1/`), portal (`/portal/`), store (`/store/`), and dynamic assets endpoints.
- **JavaScript Localization URL:** `/jsi18n/` endpoint powered by `django.views.i18n.JavaScriptCatalog`.

---

## 3. Architecture Verdict
The architecture is comprehensive, modular, and strictly structured. Separation of concerns between core tenancy, commercial modules, communication hubs, and client portals is fully established without circular dependencies.

