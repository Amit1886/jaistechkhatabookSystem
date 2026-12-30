# STEP 5 & ROADMAP STEPS 1–5: DASHBOARD INTEGRATION ARCHITECTURE AUDIT

**Project:** JaisTech ERP / Billentra  
**Roadmap Scope:** Steps 1–5 Integration into Main Business Dashboard (`/accounts/dashboard/`)  
**Repository:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**Baseline HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Date:** 2026-11-26  
**Auditor:** Antigravity AI Engine  

---

## 1. EXECUTIVE SUMMARY

The user reported that while Roadmap Steps 1–5 (Central Unique IDs, Omni-Search, Supplier 360°, RFQ/Quotation/PO Approvals, and Smart Stock Reorder Rules) have been implemented and verified via backend test suites, their business impact was not visibly integrated into the main primary operating dashboard at `/accounts/dashboard/`.

This audit establishes the exact view architecture, template hierarchy, context variables, styling, polling infrastructure, and authoritative services required to seamlessly integrate real-time inventory health, reorder recommendations, and procurement visibility into `/accounts/dashboard/` without modifying core business profile structures or redesigning the dashboard.

---

## 2. DASHBOARD ARCHITECTURE & ROUTING

1. **URL Route:** `/accounts/dashboard/`
   - Named route: `accounts:dashboard`.
   - Controller: `accounts.views.dashboard` in `accounts/views.py`.
2. **Template:** `accounts/templates/accounts/dashboard.html` extending `accounts/base.html`.
3. **Authentication & Tenant Scoping:**
   - Decorated with `@login_required` and `@xframe_options_exempt`.
   - Primary active user: `request.user` (User ID: 1, `Shadab`).
   - Tenant isolation enforced strictly by filtering all models by `owner=request.user`.
4. **Business Profile & Plan Information:**
   - Sourced from `accounts.models.UserProfile` linked to `request.user`.
   - Business Name: `profile.business_name|default:"N/A"` (resolved to `Billentra Technologies Pvt Ltd`).
   - Mobile: `profile.mobile|default:"N/A"` (resolved to `9876543210`).
   - Subscription: `profile.plan.name` & `profile.plan.price` (resolved to `Premium Plan ₹999.00`).
   - **Safety Rule:** All profile elements are dynamically rendered from models and context tags; zero hardcoding.
5. **Existing Layout & Widgets:**
   - Smart Dashboard Information Center with live clock (`smartClock`), weather (`smartWeatherBtn`), leaves, calendar, quick calculator, and interactive map.
   - Financial Summary Row: Total Credit, Total Debit, Net Balance, Loyalty Points.
   - Commerce Quick Actions and Recent Transactions.
   - Customer & Support Workspace.

---

## 3. INTEGRATION TARGETS (STEPS 1–5 REUSE MATRIX)

| Roadmap Step | Domain Capability | Existing Authoritative Service / Model | Main Dashboard Integration Widget |
|---|---|---|---|
| **Step 5** | Smart Stock Reorder Rules & Replenishment Engine | `procurement.stock_reorder_service.StockReorderService` | **Inventory Health & Smart Reorder Hub**: KPI cards (Reorder Due, Critical Stock, Out of Stock, Overstock, Suggested Reorder Qty, Pending Incoming Stock, Exceptions) + Compact Reorder Table |
| **Step 4** | RFQ, Quotations, POs & Approvals | `procurement.models.ProcurementRFQ`, `SupplierQuotation`, `commerce.models.Order` (`order_type='PURCHASE'`) | **Procurement Activity Card**: Open POs, Active RFQs, Quotations awaiting review, and Pending Approvals |
| **Step 5.1 / 10-11** | Goods Receipt Notes & 3-Way Matching | `procurement.models.GoodsReceiptNote`, `ThreeWayMatch` | **Warehouse Inbound & Quality Card**: Dock receipts in inspection & match discrepancies |
| **Step 3** | Supplier 360° Workspace | `procurement.models.SupplierProduct`, `commerce.models.Party` | Supplier readiness, unconfigured rules, and vendor alerts |
| **Step 1–2** | Central IDs & Omni-Search | `CentralIdentityService` | Clickable document links, transaction tracing, and quick search |

---

## 4. REAL-TIME REFRESH MECHANISM

To achieve live updates without flickering or full-page reload:
1. **Initial Server-Side Render:** `accounts.views.dashboard` injects authoritative `reorder_summary`, `procurement_summary`, and `reorder_items` directly into the initial template context.
2. **Lightweight JSON API Endpoint:** Dedicated GET endpoint `/accounts/dashboard/api/reorder-live/` returning tenant-scoped JSON:
   - Summary counts (`reorder_due`, `critical`, `out_of_stock`, `overstock`, `suggested_qty`, `incoming_stock`, `exceptions`).
   - Procurement stats (`open_pos`, `active_rfqs`, `pending_quotes`, `pending_grns`, `match_exceptions`).
   - Compact table items (top items requiring replenishment).
   - Timestamp (`last_updated`).
3. **Safe Polling Engine:**
   - 20-second background polling cycle.
   - Anti-overlap request locks (`isFetching` flag).
   - Proper lifecycle cleanup (`clearInterval` on page unload).
   - Stale-data indicator and live "Last updated" clock badge.
   - Zero database mutations during refresh.

---

## 5. FINANCIAL & SYSTEM INVARIANTS BEFORE INTEGRATION

- `PRAGMA integrity_check`: **`[('ok',)]`**
- `BankTransaction` Count: **709** (BT #1, #24, #27 strictly ₹4,500.00 each)
- `LedgerTransaction` Count: **587** (Vouchers #405, #406 unmodified)
- `LedgerEntry` Count: **1,230**
- `StockLedger` Mutations: **0**

---
*Signed by: Antigravity AI Engine | Audit Complete*
