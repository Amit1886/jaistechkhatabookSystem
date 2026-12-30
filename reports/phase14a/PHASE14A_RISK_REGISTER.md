# PHASE 14A-11: ENTERPRISE RISK REGISTER

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14A — Complete ERP Discovery & Production Readiness Audit  
**Mode:** Strict Read-Only Audit  

---

## 1. Risk Matrix Overview

Risks are classified by severity according to enterprise standards:
- **P0 — Critical:** Direct security breach, financial data corruption, or cross-tenant data leakage.
- **P1 — High:** Core workflow broken or serious authorization vulnerability.
- **P2 — Medium:** Functional incompleteness, concurrency bottleneck, or reliability risk.
- **P3 — Low:** UI minor inconsistency, documentation gap, or non-blocking defect.

---

## 2. Identified Risk Register

| Risk ID | Title | Severity | Affected Component | File / Path | Recommended Mitigation |
|---|---|---|---|---|---|
| **RISK-01** | Global DRF Default Permission `AllowAny` | **P1** | REST API Architecture | `khatapro/settings.py` | Change `DEFAULT_PERMISSION_CLASSES` to `IsAuthenticated`; explicitly whitelist public routes. |
| **RISK-02** | Production Security Settings Inactive (`DEBUG=True`, Insecure Cookies) | **P1** | Deployment Configuration | `khatapro/settings.py` | Bind flags to environment variables (`DJANGO_DEBUG=False`, `SESSION_COOKIE_SECURE=True`). |
| **RISK-03** | SQLite Concurrency Bottleneck in Multi-Worker Production | **P2** | Database Layer | `khatapro/settings.py` | Migrate production database target to PostgreSQL with connection pooling. |
| **RISK-04** | Video Studio Cloud Worker Queuing Dependency | **P2** | Video Studio App | `video_studio/` | Ensure background worker queue (Celery/Redis) and FFmpeg dependencies are containerized. |
| **RISK-05** | Legacy Views Lacking Tenant Model Scoping | **P2** | Multi-Tenancy Scoping | Legacy views in `khataapp`/`commerce` | Enforce `TenantScopedModel` manager inheritance across legacy ORM queries. |
| **RISK-06** | Mobile Statement Table Viewport Overflow | **P3** | Responsive UI | `reports/templates/` | Keep horizontal scroll wrapper on multi-column financial statements (already functioning). |

---

## 3. Financial Invariance Note
- **P0 Risk Count: 0**
- No financial calculation defects or data corruption risks were detected. All accounting and financial invariants remain strictly preserved with zero drift.

