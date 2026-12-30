# PHASE 11B-2 SUBPHASE 2D — POSTED RECORD IMMUTABILITY REPORT

**Status:** IMPLEMENTED & VERIFIED  
**Scope:** Gate 2D — Signal-level immutability guards preventing mutation or deletion of posted procurement documents.

## Summary of Changes
1. **`procurement/signals.py` & `procurement/apps.py`**:
   - Registered `pre_save` and `pre_delete` receivers for posted `GoodsReceiptNote`, `GoodsReceiptItem`, `ThreeWayMatch`, `PurchaseInvoice`, and `PurchaseItem`.
   - Raises `ValidationError` on any attempt to mutate or delete a posted record.
2. **Verification**:
   - `test_07_posted_record_immutability_blocks_mutation_and_delete`: PASSED (confirmed `ValidationError` raised on both `grn.save()` and `grn.delete()` after `accept_grn`).
