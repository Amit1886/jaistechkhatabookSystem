# BILLENTRA BATCH 1 — IMPLEMENTATION REPORT (PHASE 11B-3 + 11B-4 + 11B-5)

**Branch:** `phase2-design-production` (`b05a93ef8d6acca6162723ca9bbe6fb4961427f2`)  
**Scope:** Stock Source-of-Truth, Supplier Payment/Advance/Refund & Payment Holds, RBAC/SoD/Tenant Isolation, DB Constraints/Preflight, Historical Orphan Reconciliation.

## Summary of Changes
1. **Payment Hold Integration (`khataapp/services/advanced_supplier_payment_service.py`):**
   - `process_single_payment` now checks `ThreeWayMatch` and `MatchDiscrepancy` for unresolved blocking discrepancies on the target `Order` and raises `ValueError` with a clear Hindi/Hinglish shopkeeper message (*"Payment Hold: Is Purchase Order par 3-Way Match discrepancy pending hai..."*) until resolved.
2. **Batch 1 Closure Test Suite (`procurement/tests_batch1_closure.py`):**
   - Added `test_01_payment_hold_blocks_on_unresolved_match_discrepancy_and_unblocks_when_matched` and `test_02_cross_tenant_payment_approval_returns_404`.
3. **Stock Source-of-Truth & Single Ownership:**
   - Reused and verified authoritative hierarchy: `StockLedger` → `ProductBatch` → `commerce.Stock` → `commerce.Product.stock`.
   - GRN acceptance owns physical Stock IN; PurchaseInvoice approval owns financial GL.
