# STEP 6 — REAL-TIME REPLENISHMENT ENGINE: READ-ONLY ARCHITECTURE AUDIT

**Project:** JaisTech ERP / Billentra  
**Milestone:** Step 6 of 16 (Real-Time Replenishment Engine)  
**Branch:** `phase2-design-production`  
**Current HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Status:** **AUDIT PASSED / READY FOR IMPLEMENTATION**  

---

## 1. REPOSITORY BASELINE & INTEGRITY

1. **Branch & HEAD Verification:**
   - Active Branch: `phase2-design-production`
   - Verified HEAD: `b05a93ef8d6acca6162723ca9bbe6fb4961427f2` (100% matches expected baseline).
   - Zero destructive git commands (`reset`, `clean`, `stash`, `discard`) executed.
2. **Database Integrity:**
   - SQLite `PRAGMA integrity_check` verified clean: `[('ok',)]`.
3. **Financial Invariants (db.sqlite3):**
   - `BankTransaction` count: **709** (BT #1, #24, #27 = ₹4,500.00 each)
   - `LedgerTransaction` count: **589** (Vouchers #405, #406 unmodified)
   - `LedgerEntry` count: **1,234**
   - `StockLedger` count: **152**

---

## 2. REUSE MATRIX & STEP 5 CALCULATION REUSE

| Domain Need | Authoritative Model / Service | Reuse Plan in Step 6 | Duplication Prevention |
|---|---|---|---|
| **Reorder Calculation** | `procurement.stock_reorder_service.StockReorderService` | Direct call to `evaluate_reorder()` and `get_inventory_breakdown()` | **Zero duplicate math.** Step 5 engine remains the sole mathematical source for ROP, ADD, Effective Stock, and Suggested Qty. |
| **Reorder Policies** | `procurement.models.StockReorderRule` | Rule resolution and threshold configuration | Reused across product, warehouse, category, and tenant tiers. |
| **Physical Inventory** | `commerce.models.Stock` | Real-time stock querying | Reused exclusively. |
| **Open PO Pipeline** | `commerce.models.Order` (`order_type='PURCHASE'`) | Tracking incoming purchase pipeline | Reused without double-counting. |
| **Dock GRN Receipts** | `procurement.models.GoodsReceiptNote` | Tracking dock goods awaiting quality acceptance | Reused without double-counting. |
| **Committed Demand** | `commerce.models.OrderItem` (`order__order_type='SALE'`) | Reserved pending sales order quantities | Reused exclusively. |
| **Main Dashboard** | `/accounts/dashboard/` & `/accounts/dashboard/api/reorder-live/` | Extended to render Step 6 Real-Time Replenishment Center & live polling | Preserves existing layout, live clock, weather, profile, and recent transactions. |

---

## 3. REAL-TIME EVENT TRIGGERS & PROPOSAL LIFECYCLE

### A. Evaluated Triggers:
1. `REORDER_POINT_BREACHED`: Effective stock falls below configured ROP.
2. `CRITICAL_SAFETY_BREACHED`: Effective stock falls below safety buffer.
3. `OUT_OF_STOCK`: Available physical stock reaches zero.
4. `DEMAND_SPIKE`: Significant surge in recent sales velocity.
5. `SUPPLIER_DELIVERY_DELAY`: Overdue open purchase order delivery impacting safety buffer.
6. `INCOMING_STOCK_CANCELLATION`: Cancelled purchase order dropping effective stock below threshold.
7. `RESERVATION_IMPACT`: High reservation commitments creating a net deficit.
8. `RULE_CHANGE`: Threshold or lead time updates triggering immediate replenishment demand.

### B. Proposal Lifecycle Model:
To track actionable replenishment proposals without creating premature purchase orders, we introduce:
- `ReplenishmentProposal` (`procurement_replenishment_proposals`)
- Statuses: `DETECTED`, `PENDING_REVIEW`, `READY_FOR_ACTION`, `ON_HOLD`, `RESOLVED`, `DISMISSED`, `EXPIRED`.
- Supports idempotent updates, auto-resolution when covered by new purchase orders/GRNs, and full audit logging.
- `ReplenishmentActivityLog` (`procurement_replenishment_activity_logs`) for real-time audit feed.

---

## 4. STRICT ROADMAP BOUNDARIES

- Step 6 handles **replenishment intelligence and proposal management**.
- Automatic Purchase Order generation, vendor quotation comparison (Step 7), and purchase requisition workflows (Step 8) are **strictly prohibited** in Step 6.
- Proposals remain reviewable and actionable with clear governance handoff.

---
*Signed by: Antigravity AI Engine | Audit Completed Successfully*
