# STEP 5 — REORDER RULE ENGINE DESIGN SPECIFICATION

**Project:** JaisTech ERP / Billentra  
**Roadmap Stage:** Step 5 of 16 (Smart Stock Reorder Rules)  
**Branch:** `phase2-design-production`  
**Expected HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  

---

## 1. ARCHITECTURAL OVERVIEW

The Smart Stock Reorder Rules Engine establishes the mathematical calculation and policy configuration framework for intelligent inventory replenishment. It solves the critical operational questions:
- Which products and warehouses require replenishment?
- Exactly when should replenishment be initiated?
- How much quantity should be ordered?
- Which supplier should be selected under what commercial terms?
- Are existing physical stock, pending purchase orders, and dock receipts sufficient to avoid overstocking?

### Strict Boundary Enforcement
Step 5 is strictly a **rules and calculation phase**. It performs zero automated purchase order creation, zero inventory adjustments, and zero financial ledger postings.

```
+----------------------------------------------------------------------------------------------------+
|                                    SMART STOCK REORDER ENGINE                                      |
+----------------------------------------------------------------------------------------------------+
|  1. Configuration Layer:                                                                           |
|     StockReorderRule (Product, Category, Warehouse, Tenant Default, Precedence, ROP, MOQ, Multiples)|
|                                                                                                    |
|  2. Demand & Supply Aggregation Layer:                                                             |
|     - Sales Velocity (Average Daily Demand over 7, 15, 30, 60, 90 days)                            |
|     - Physical Stock (commerce.Stock)                                                              |
|     - Confirmed Incoming Stock (Open POs + Draft Dock GRNs)                                        |
|     - Committed Outgoing Stock (Confirmed Sales Orders pending dispatch)                           |
|                                                                                                    |
|  3. Mathematical Evaluation:                                                                       |
|     - Effective Stock = Physical + Incoming - Committed                                            |
|     - Reorder Point (ROP) = (ADD × Lead Time) + Safety Stock                                       |
|     - Raw Demand = max(0, Max Stock - Effective Stock)                                             |
|     - Suggested Qty = Round_Up_To_Multiple(max(Raw Demand, MOQ))                                   |
|                                                                                                    |
|  4. Recommendation Output:                                                                         |
|     - Status: NORMAL, WATCH, REORDER_DUE, CRITICAL, OUT_OF_STOCK, OVERSTOCK, etc.                  |
|     - Preferred Supplier, MOQ, Unit Cost, Estimated Capital                                        |
|     - Full Audit Explanation & Calculation Trace                                                   |
+----------------------------------------------------------------------------------------------------+
```

---

## 2. REORDER RULE MODEL & INHERITANCE HIERARCHY

The model `procurement.models.StockReorderRule` (`procurement_stock_reorder_rules`) implements fine-grained hierarchical rule resolution with 5 tiers of precedence:

1. **Tier 1 (Product + Warehouse):** Highest specificity. Overrides all other rules for product $P$ at warehouse $W$.
2. **Tier 2 (Product Global):** Applies to product $P$ across all warehouses where no Tier 1 rule exists.
3. **Tier 3 (Category + Warehouse):** Applies to all products in category $C$ at warehouse $W$.
4. **Tier 4 (Category Global):** Applies to all products in category $C$ across all warehouses.
5. **Tier 5 (Tenant Default):** Global fallback rule for unconfigured products.

Within each tier, the `priority` integer (default: 10) allows user-driven override ranking.

---

## 3. CORE CALCULATION FORMULAS

### A. Average Daily Demand (ADD)
Configurable over observation windows $W \in \{7, 15, 30, 60, 90\}$ days:
$$\mathbf{ADD} = \frac{\sum_{\text{order}\_\text{type} = \text{'SALE'}} \text{OrderItem.qty}}{W}$$
*Cancelled and rejected orders are strictly excluded.*

### B. Effective Available Stock ($S_{eff}$)
$$\mathbf{S_{eff}} = S_{phys} + S_{po} + S_{grn} - S_{commit}$$
- $S_{phys}$: Real-time quantity in `commerce.models.Stock`.
- $S_{po}$: Unfulfilled line items in `commerce.models.Order` (`order_type='PURCHASE'`).
- $S_{grn}$: Un-posted items currently in inspection under `procurement.models.GoodsReceiptItem` (`status='draft'`).
- $S_{commit}$: Open sales orders awaiting shipment.

### C. Reorder Point (ROP)
$$\mathbf{ROP} = (\mathbf{ADD} \times L) + SS$$
- $L$: Supplier Lead Time in days (from rule or `SupplierProduct.delivery_days`).
- $SS$: Safety Stock buffer.

### D. Reorder Quantity ($Q_{reorder}$)
When $S_{eff} \le \mathbf{ROP}$:
$$\text{Raw Quantity} = \max(0, \text{Max Stock} - S_{eff})$$
$$\text{MOQ Adjusted} = \max(\text{Raw Quantity}, \text{MOQ})$$
$$Q_{reorder} = \left\lceil \frac{\text{MOQ Adjusted}}{\text{Multiple}} \right\rceil \times \text{Multiple}$$
*Negative recommendations are strictly prohibited.*

---

## 4. STATUS STATE MACHINE

| Status | Trigger Condition | Operational Action |
|---|---|---|
| `OUT_OF_STOCK` | $S_{phys} \le 0$ | Immediate expedited replenishment required. |
| `CRITICAL` | $S_{eff} \le SS$ | Safety stock breached. High priority replenishment. |
| `REORDER_DUE` | $S_{eff} \le \mathbf{ROP}$ | Normal replenishment trigger point reached. |
| `WATCH` | $\mathbf{ROP} < S_{eff} \le \mathbf{ROP} \times 1.15$ | Approaching reorder boundary. Monitor demand. |
| `NORMAL` | $\mathbf{ROP} \times 1.15 < S_{eff} \le \text{Max Stock}$ | Healthy operating inventory level. |
| `OVERSTOCK` | $S_{eff} > \text{Max Stock}$ | Excess inventory. Restrict incoming POs. |
| `SUPPLIER_UNAVAILABLE` | Replenishment due, but preferred supplier is inactive/missing | Managerial exception queue alert. |
| `INSUFFICIENT_HISTORY` | Product age $< 7$ days or zero sales history | Relies on safety buffer baseline. |
| `RULE_NOT_CONFIGURED` | No product rule or category default configured | Prompt to configure replenishment rule. |

---
*Signed by: Antigravity AI Engine | Design Specification Verified*
