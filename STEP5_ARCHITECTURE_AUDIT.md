# STEP 5 — SMART STOCK REORDER RULES: PRE-IMPLEMENTATION ARCHITECTURE AUDIT

**Repository:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**Baseline HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Audit Date:** 2026-11-26  
**Auditor:** Antigravity AI Engine  

---

## 1. EXECUTIVE SUMMARY & OBJECTIVE

This architecture audit establishes the exact data models, authoritative sources, calculation formulas, and inheritance mechanics required to implement the **Smart Stock Reorder Rules Engine** (Step 5 of the 16-Step Master Roadmap) for JaisTech ERP / Billentra.

The primary objective of Step 5 is to establish the calculation and configuration foundation for intelligent replenishment without executing automated purchasing or mutating operational ledgers. Step 5 calculates:
1. Which products need replenishment.
2. Which warehouses require replenishment.
3. When to reorder (Reorder Point = Average Daily Demand × Supplier Lead Time + Safety Stock).
4. How much quantity to reorder (Required = Max Stock - Effective Stock, subject to MOQ and Reorder Multiples).
5. Which supplier should be considered (Preferred and Alternative suppliers).
6. Whether existing physical stock, reserved stock, and incoming purchase orders/GRNs are sufficient.

---

## 2. REUSE AND PRESERVATION MATRIX

| Domain Capability | Existing Authoritative Model / Service | Reuse Plan in Step 5 | Duplication Prevention |
|---|---|---|---|
| **Product Master** | `commerce.models.Product` | Direct FK / Reference | No duplicate product models. Reuses existing `Product.min_stock`, `category`, `unit`, `sku`. |
| **Warehouse Master** | `commerce.models.Warehouse` | Direct FK / Reference | No duplicate warehouse entities. |
| **Product Category** | `commerce.models.Category` | Direct FK / Reference | Enables category-level rule defaults and inheritance. |
| **Physical Stock Balance** | `commerce.models.Stock` (`product`, `warehouse`, `quantity`) | Direct query for physical warehouse stock balance | Preserved strictly. Authoritative for `Stock.quantity`. |
| **Historical Stock Movements** | `ledger.models.StockLedger` | Movement auditing and verification | Zero stock mutations in Step 5. |
| **Sales & Historical Demand** | `commerce.models.OrderItem` (`order__order_type='SALE'`) | Calculates historical sales velocity across 7, 15, 30, 60, 90-day windows | Excludes cancelled/reversed orders; handles returns. |
| **Supplier Master** | `commerce.models.Party` (`party_type='supplier'`) | Direct FK for `preferred_supplier` & alternatives | Strictly reuses `Party`. No new supplier master tables. |
| **Supplier-Product Mapping** | `procurement.models.SupplierProduct` | Direct lookup for supplier pricing, lead time (`delivery_days`), and `moq` | No duplicate supplier catalogs. Reuses existing Step 3 & 4 mapping. |
| **Pending Purchase Orders** | `commerce.models.Order` (`order_type='PURCHASE'`, status not cancelled/paid/completed) | Tracks outstanding PO quantities per product & warehouse | Prevents double-reordering. |
| **Pending Goods Receipts** | `procurement.models.GoodsReceiptNote` & `GoodsReceiptItem` (`status='draft'`, `is_stock_posted=False`) | Tracks in-inspection goods receipt items awaiting acceptance | Seamlessly integrates Step 5 Goods Receipt Notes. |
| **Tenant Isolation** | `owner` (`django.contrib.auth.models.User`) | Direct foreign key and query filtering | Full multi-tenant isolation enforced. |

---

## 3. AUTHORITATIVE SOURCES OF INVENTORY & SUPPLY METRICS

1. **Available Physical Stock ($S_{phys}$):**
   - Source: `commerce.models.Stock.objects.filter(owner=tenant, product=product, warehouse=warehouse).first().quantity`.
   - Fallback: If no warehouse record exists, defaults to 0.

2. **Reserved / Committed Stock ($S_{commit}$):**
   - Source: Open, confirmed sales orders pending delivery (`OrderItem.objects.filter(order__owner=tenant, order__order_type='SALE', order__status__in=['confirmed', 'accepted'], product=product, warehouse=warehouse)` minus already invoiced/dispatched quantity).

3. **In-Transit / Pending Purchase Order Stock ($S_{po}$):**
   - Source: Open purchase orders confirmed with suppliers but not yet received (`OrderItem.objects.filter(order__owner=tenant, order__order_type='PURCHASE', order__status__in=['pending', 'confirmed', 'accepted', 'partial'], product=product, warehouse=warehouse)`).
   - Quantity: `qty - invoiced_qty` (or unfulfilled portion).

4. **In-Inspection / Pending GRN Stock ($S_{grn}$):**
   - Source: `GoodsReceiptItem.objects.filter(grn__owner=tenant, grn__status='draft', grn__is_stock_posted=False, product=product, grn__warehouse=warehouse).aggregate(Sum('received_quantity'))`.

5. **Confirmed Incoming Stock ($S_{incoming}$):**
   - $S_{incoming} = S_{po} + S_{grn}$ (ensuring un-posted GRN quantities against an existing PO do not double-count).

6. **Effective Available Stock ($S_{eff}$):**
   $$\mathbf{S_{eff} = S_{phys} + S_{incoming} - S_{commit}}$$

7. **Historical Sales Velocity (Average Daily Demand $\mathbf{ADD}$):**
   - Configurable observation windows: $W \in \{7, 15, 30, 60, 90\}$ days.
   - Aggregate sales:
     $$Q_{sold} = \sum \text{OrderItem.qty} \quad \text{for } \text{Order.order\_type='SALE'}, \text{created\_at} \ge (T - W), \text{status} \notin [\text{'cancelled'}, \text{'rejected'}]$$
   - $$\mathbf{ADD = \frac{Q_{sold}}{W}}$$

8. **Supplier Lead Time ($L$):**
   - Primary: Rule configuration `supplier_lead_time_days`.
   - Fallback 1: `SupplierProduct.delivery_days` for the preferred supplier.
   - Fallback 2: Default 7 days.

9. **Safety Stock ($SS$):**
   - Configured manually or computed dynamically based on demand volatility and lead-time buffer.

10. **Reorder Point ($ROP$):**
    $$\mathbf{ROP = (ADD \times L) + SS}$$

11. **Reorder Quantity ($Q_{reorder}$):**
    $$\text{Raw Demand} = \max(0, \text{Maximum Stock} - S_{eff})$$
    - If $\text{Raw Demand} > 0$ and $\text{Raw Demand} < \text{MOQ}$, apply $\text{MOQ}$.
    - Round up to the nearest multiple of `reorder_multiple` (e.g., box/pack sizes).
    - If $S_{eff} \ge ROP$, $Q_{reorder} = 0$.

---

## 4. REORDER RULE CONFIGURATION ARCHITECTURE & PRECEDENCE

To avoid duplicating existing entities, we introduce a single high-performance model in `procurement.models`:
`StockReorderRule` (`procurement_stock_reorder_rules`)

### Fields:
- `owner` (FK `User`) — Multi-tenant ownership.
- `product` (FK `Product`, nullable) — Product-specific rule.
- `category` (FK `Category`, nullable) — Category-level default rule.
- `warehouse` (FK `Warehouse`, nullable) — Warehouse-specific rule.
- `min_stock` (Decimal) — Minimum threshold.
- `max_stock` (Decimal) — Maximum holding capacity / ceiling.
- `safety_stock` (Decimal) — Buffer stock.
- `reorder_point` (Decimal, optional override) — Explicit ROP if manual; if null, computed dynamically.
- `preferred_supplier` (FK `Party`, limit_choices_to `party_type='supplier'`) — Primary vendor.
- `alternative_suppliers` (ManyToManyField `Party`) — Fallback vendors.
- `supplier_lead_time_days` (IntegerField, default 7) — Delivery turnaround in days.
- `moq` (Decimal, default 1) — Minimum order quantity.
- `reorder_multiple` (Decimal, default 1) — Batch packaging multiple.
- `demand_period_days` (IntegerField, default 30, choices: 7, 15, 30, 60, 90).
- `review_frequency` (CharField: DAILY, WEEKLY, MONTHLY).
- `is_active` (BooleanField, default True).
- `effective_date` (DateField).
- `priority` (IntegerField, default 10).
- `created_by` / `updated_by` (FK `User`).
- `created_at` / `updated_at` (DateTimeField).

### Inheritance Precedence:
When evaluating the reorder rule for a given `(Product P, Warehouse W)`:
1. **Tier 1 (Highest Precedence):** Exact Product + Exact Warehouse (`product=P, warehouse=W`).
2. **Tier 2:** Product-specific default across all warehouses (`product=P, warehouse=None`).
3. **Tier 3:** Category-specific + Warehouse-specific (`category=P.category, warehouse=W, product=None`).
4. **Tier 4:** Category-specific across all warehouses (`category=P.category, warehouse=None, product=None`).
5. **Tier 5 (Lowest Precedence):** Tenant-wide global default (`product=None, category=None, warehouse=None`).

---

## 5. REORDER STATUS ENGINE SPECIFICATION

Every calculation produces a structured recommendation containing:
- `status`:
  - `OUT_OF_STOCK`: $S_{phys} \le 0$.
  - `CRITICAL`: $S_{eff} \le SS$ (effective stock breached safety stock).
  - `REORDER_DUE`: $S_{eff} \le ROP$.
  - `WATCH`: $ROP < S_{eff} \le ROP \times 1.15$ (approaching reorder threshold).
  - `NORMAL`: $ROP \times 1.15 < S_{eff} < \text{Maximum Stock}$.
  - `OVERSTOCK`: $S_{eff} > \text{Maximum Stock}$.
  - `SUPPLIER_UNAVAILABLE`: Reorder due, but preferred supplier is inactive or missing.
  - `INSUFFICIENT_HISTORY`: Less than 7 days of sales activity, defaulting to safety stock / manual thresholds.
  - `RULE_NOT_CONFIGURED`: Product has no specific or inherited reorder rule.
- `explanation`: Human-readable, auditable breakdown detailing physical stock, pending POs, pending GRNs, commitments, effective stock, average daily demand, lead time, safety stock, and calculation trace.

---

## 6. FINANCIAL & INVENTORY INVARIANTS BEFORE STEP 5

As verified on `db.sqlite3` (`PRAGMA integrity_check: [('ok',)]`):
- `BankTransaction` count: **709**
  - BT #1: **₹4,500.00**
  - BT #24: **₹4,500.00**
  - BT #27: **₹4,500.00**
- `LedgerTransaction` count: **587**
  - LT #405: Preserved original voucher
  - LT #406: Bank GL Reclassification voucher (strictly unmodified)
- `LedgerEntry` count: **1,230**
- Step 5 is strictly a calculation and rule configuration engine:
  - **Zero automated Purchase Orders generated.**
  - **Zero automated Stock Ledger mutations.**
  - **Zero automated General Ledger vouchers created.**

---
*Signed by: Antigravity AI Engine | Audit Completed Successfully*
