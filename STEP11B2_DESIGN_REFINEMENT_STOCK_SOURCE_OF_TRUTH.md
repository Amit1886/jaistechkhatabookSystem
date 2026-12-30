# STEP 11B-2 DESIGN REFINEMENT — STOCK SOURCE OF TRUTH

**Project:** JaisTech ERP / Billentra  
**Models Audited:** `ledger.StockLedger`, `procurement.ProductBatch`, `commerce.Stock`, `commerce.Product.stock`, `commerce.Inventory`, `products.WarehouseInventory`  

---

## 1. Observed Reality in Codebase & Primary `db.sqlite3`

During read-only inspection of `commerce/`, `procurement/`, `ledger/`, `reports/`, `pos/`, `storefront/`, and `db.sqlite3`:

| Model / Field | Current Writers | Current Consumers | Observed `db.sqlite3` Drift Proof |
|---|---|---|---|
| **`ledger.StockLedger`** | `sync_stock_ledger` (`accept_grn`, `post_invoice`, `post_stock_transfer`, `post_return_note`) | `reports/views.py:55-75` (`net_stock = total_in - total_out`), `commerce/views.py:1193` (`product_detail`) | `owner=320, prod=149`: `tot_in = 48` (includes `42` from deleted GRNs `6,12,15,26,30,34,38` + `6` from `GRN 42`). `owner=5, prod=9`: `sl_net = -12` (sales posted without opening `StockLedger`). |
| **`procurement.ProductBatch`** | `ProductBatchService.record_batch_receipt` (`accept_grn`) | `ProductBatchService.allocate_fefo`, `views_grn_workflow.py` (`batch_list`, `batch_detail`, `grn_detail`) | `owner=320, prod=149`: `Batch 23 (10) + Batch 24 (5) + Batch 25 (6) = 21` (`Batch 23 & 24` have `grn_id=None`). |
| **`commerce.Stock.quantity`** (per `product`, `warehouse`) | `accept_grn` (`grn_workflow_service.py:478-484`: non-atomic `int(Decimal(qty) + acc_qty)`), `commerce/views.py:1532` (manual `Stock` form) | `procurement/stock_reorder_service.py:155` (`physical_stock = Sum(Stock.quantity)`), `commerce/views.py:975, 1333, 1471` (`get_product_stock`) | Matches `StockLedger` on `owner=320, prod=149, wh=7` (`48`) and `owner=332, wh=27` (`50/30/90`), **but drifts** on `owner=5, prod=9` (`Stock=100` vs `StockLedger=-12`). Also truncates fractional `acc_qty` via `int()`. |
| **`commerce.Product.stock`** (scalar field) | `commerce/views.py:1259` (manual edit), `commerce/api_sync.py:499`, product create | `commerce/views.py:1202` (`inventory_valuation`), `commerce/views.py:1340, 1348` (`get_product_stock` fallback), `commerce/views.py:4716`, `reports/views.py:73` (when `net_stock is None`) | **`accept_grn` NEVER updates it!** Proven in `db.sqlite3`: `owner=332` `prod 226..239` all have **`Product.stock = 0`** while `Stock=50/90`; `owner=320 prod 149` has `Product.stock = 10` vs `Stock = 48`! |
| **`products.WarehouseInventory`** | `storefront/store_views.py`, `storefront/signals.py` | `pos/views.py:113`, `storefront/views.py` | Storefront/POS catalog bridge synced when `Product.save()` triggers `sync_commerce_product_to_storefront`. |

---

## 2. Authoritative Hierarchy Designation

1. **Authoritative Movement Audit Log (`StockLedger`):**
   - `ledger.StockLedger` is the **authoritative immutable movement history** (`IN`/`OUT` with `reference_type`, `reference_id`, `reference_line_id`, `warehouse_id`). Every procurement receipt (`accept_grn`) and return (`post_return_note` when `adjust_stock=True`) must write here via `sync_stock_ledger` exactly once.
2. **Authoritative Lot / Expiry / Valuation Sub-Ledger (`ProductBatch`):**
   - `procurement.ProductBatch` is authoritative for batch/expiry/lot availability and landed `unit_cost` (`available_quantity`, FEFO allocation). Sum of `accepted_quantity` from GRNs must equal batch `accepted_quantity` created by `accept_grn`.
3. **Operational Warehouse Balance Cache (`commerce.Stock.quantity`):**
   - Authoritative warehouse-level operational cache (`product`, `warehouse`) for real-time order/reorder checks (`stock_reorder_service.py`, `get_product_stock`), updated **atomically inside the same `transaction.atomic()` block** whenever `accept_grn` posts `StockLedger(IN)`.
4. **Legacy Aggregate Scalar (`commerce.Product.stock`):**
   - **Legacy compatibility scalar ONLY** (kept synchronized by derived aggregation for legacy valuation/API views `commerce/views.py:1202, 1348, 4716`). Never treated as primary truth for multi-warehouse accounting.

---

## 3. Safe Synchronization & Non-Destructive Reconciliation Design

### 3.1 Real-Time Forward Synchronization (Inside `accept_grn`, Zero Historical Rewrite)
1. **Atomic Warehouse Stock Lock & Increment:**
   - Replace `grn_workflow_service.py:478-484` read-modify-write with:
     - `Stock.objects.get_or_create(product=item.product, warehouse=grn.warehouse, defaults={"quantity": 0})`
     - Lock row (`Stock.objects.select_for_update().get(id=stock_obj.id)`)
     - Increment atomically via `F("quantity") + int(acc_qty.to_integral_value(rounding=ROUND_HALF_UP))` (emitting a warning or preserving fractional remainder in `StockLedger` & `ProductBatch` while clearly noting `Stock.quantity` is `IntegerField` until optional schema decimal upgrade in `11B-5`!).
2. **Synchronize `commerce.Product.stock` Derived Cache:**
   - Inside `accept_grn` (after updating `commerce.Stock`), recompute derived total `total_wh_qty = Stock.objects.filter(product=item.product).aggregate(s=Coalesce(Sum("quantity"), 0))["s"]` (or increment `Product.objects.filter(id=item.product_id).update(stock=total_wh_qty)` cleanly without firing unrelated heavy signals unless catalog sync is needed — or document exact sync helper `sync_product_cached_stock(product_id)`!).
   - *Design Note:* Using `total_wh_qty` from `commerce.Stock` avoids blindly adding `acc_qty` onto stale `Product.stock` values where `Product.stock` previously diverged (`10` vs `48`) or stayed `0` (`owner=332`), converging new products smoothly while never corrupting or rewriting historical `StockLedger` / `ProductBatch` records!

### 3.2 Read-Only Drift Diagnostics (Without Changing Historical Quantities)
- Add a read-only check in the diagnostic audit command (`audit_procurement_gl_reconciliation`) reporting three distinct inventory classifications per `(owner, product, warehouse)`:
  1. `StockLedger_vs_Stock_Drift`: `sum(in - out) != Stock.quantity` (e.g., legacy `owner=5, prod=9` missing opening `StockLedger`).
  2. `StockLedger_vs_Product_Scalar_Drift`: `Stock.quantity != Product.stock` (e.g., `owner=320 prod 149`, `owner=332 prod 226..239`).
  3. `Orphaned_GRN_StockLedger`: `StockLedger(reference_type='procurement.GoodsReceiptNote')` where source `GRN` is missing (`StockLedger 209–216`, `42` units).
- **Strict Rule:** Zero automatic historical backfills or deletions in migrations or runtime services.
