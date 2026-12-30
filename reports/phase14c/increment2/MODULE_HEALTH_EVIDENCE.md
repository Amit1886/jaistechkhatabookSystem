# Phase 14C — Increment 2: Module Health Evidence Audit

**Date:** 2026-11-15  
**Target:** 18 Core ERP Modules  
**Mode:** READ-ONLY EVIDENCE-BASED AUDIT  
**Criteria:** PASS / PARTIAL / FAIL / NOT TESTED  

---

## 1. Evidence Matrix for 18 ERP Modules

| # | Module | Models | URL / View Coverage | Database Integrity | API & Permissions | UI & Rendering | Known Gaps / Production Blockers | Verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | `accounts` | 13 | Registered (`/accounts/*`) | Stable | RBAC + JWT Verified | Standard Django | None | **PASS** |
| 2 | `billing` | 20 | Registered (`/billing/*`) | Stable | FeatureGate / Quotas | Standard Django | None | **PASS** |
| 3 | `commerce` | 29 | Registered (`/commerce/*`) | Stable (144 Invoices) | Scoped to Tenant | Full ERP UI | None | **PASS** |
| 4 | `crm` | 10 | Registered (`/crm/*`) | Stable (6 Profiles) | Scoped to Tenant | Kanban & Customer 360 | None | **PASS** |
| 5 | `products` | 5 | API Registered (`/api/products/`) | Stable (33 SKUs) | ModelViewSet Scoped | Nested in Commerce UI | Independent standalone `/products/` UI delegates to `/commerce/products/` | **PARTIAL** |
| 6 | `warehouse` | 2 | API Registered (`/api/v1/platform/core/warehouses/`) | Stable | Scoped to Tenant | Nested in Commerce UI | Standalone `/warehouse/` UI routes map into `/commerce/warehouses/` | **PARTIAL** |
| 7 | `procurement` | 14 | API Registered (`/api/v1/platform/core/procurement-requests/`) | Stable | Scoped to Tenant | Custom Forms Verified | Lacks dedicated standalone non-API UI dashboard; mostly operates via API / Commerce purchase flows | **PARTIAL** |
| 8 | `pos` | 6 | Registered (`/pos/*`) | Stable | Terminal Auth Guard | Terminal POS View | Offline cart sync requires local agent | **PASS** |
| 9 | `selfcheckout` | 15 | Registered (`/pos/self-checkout/`) | Stable | Kiosk Session Guard | Kiosk Responsive UI | Requires local hardware / thermal printer integration for full kiosk operation | **PASS** |
| 10 | `ledger` | 11 | API Registered (`/api/ledger-accounts/`) | Stable | Double-Entry Guard | Views via Khata & Reports | General Ledger views integrated through `khataapp` & `reports` rather than standalone `/ledger/` UI | **PARTIAL** |
| 11 | `wallet` | 5 | Registered (`/api/v1/users/wallet-ledger/`) | Stable (9 Wallets, 544 TX) | Balance Guard | Central Wallet Views | SMS recharge checkout path has subpath `/settings/sms/recharge/checkout/` rather than `/settings/sms/recharge/` | **PARTIAL** |
| 12 | `reports` | 5 | Registered (`/reports/*`) | Stable | Permission Scoped | Statutory PDF/HTML | Scheduled delivery background worker requires Celery daemon | **PASS** |
| 13 | `content_studio` | 18 | Registered (`/studio/*`) | Stable | BrandKit Scoped | Studio Suite Editor | High memory footprint during heavy canvas rasterization | **PASS** |
| 14 | `video_studio` | 9 | Registered (`/video-studio/*`) | Stable | Scoped to Project | Video Studio Editor | Video rendering server-side queue requires external ffmpeg daemon in production | **PARTIAL** |
| 15 | `storefront` | 16 | Registered (`/store/*`) | Stable | Public + Customer Auth | Responsive E-Commerce | Shipping sandbox mocks Shiprocket API | **PASS** |
| 16 | `portal` | 6 | Registered (`/portal/*`) | Stable | PortalUser Session Guard | Customer Self-Service | None | **PASS** |
| 17 | `enterprise_control` | 15 | Registered (`/api/enterprise/*`) | Stable | ABAC / RBAC Engine | Enterprise Admin Views | Requires active Enterprise license flag for workspace partitioning | **PASS** |
| 18 | `enterprise_control_center` | 0 | Registered (`/enterprise/*`) | Hub Views | Cross-Tenant Super Admin | Control Center Dashboard | Hub view orchestrator; depends on `enterprise_control` models | **PASS** |

---

## 2. Summary Verdict
- **Full PASS (12 Modules):** `accounts`, `billing`, `commerce`, `crm`, `pos`, `selfcheckout`, `reports`, `content_studio`, `storefront`, `portal`, `enterprise_control`, `enterprise_control_center`.
- **PARTIAL (6 Modules):** `products`, `warehouse`, `procurement`, `ledger`, `wallet`, `video_studio` (operational via API / integrated sub-routes or require external daemons, but lack isolated standalone master dashboards).
- **FAIL (0 Modules):** None.

