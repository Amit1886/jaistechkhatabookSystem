# PHASE 11B-2 SUBPHASE 2B — SUPPLIER PAYMENT, ADVANCE & REFUND REPORT

**Status:** IMPLEMENTED & VERIFIED  
**Scope:** Gate 2B — Idempotent SupplierPayment, approval/rejection locking, SupplierAdvance, and Advance Refund GL uniqueness.

## Summary of Changes
1. **`khataapp/services/advanced_supplier_payment_service.py`**:
   - `process_single_payment`: Added `idempotency_key` support, `sqlite_acquire_write_lock(Order, {"id": order.id})`, `_skip_gl_post_signal = True` before `.save()`, and synchronous single GL posting when cleared.
   - `approve_supplier_payment` / `reject_supplier_payment` / `mark_cheque_cleared` / `mark_cheque_bounced`: Wrapped with `run_with_sqlite_lock_retry` + `sqlite_acquire_write_lock` + `select_for_update()`.
   - `create_supplier_advance`: Instantiates `SupplierPayment` with `_skip_gl_post_signal = True` before `.save()`.
   - `record_advance_refund`: Fixed bug where `gl_voucher` was linked before `SupplierAdvanceRefund` had an ID. Now creates `SupplierAdvanceRefund(gl_voucher=None)` first, then calls `sync_gl_transaction(..., reference_type="khataapp.SupplierPaymentRefund", reference_id=refund_record.id, reference_no=f"ADV-REFUND-{refund_record.id}")`, then updates `refund_record.gl_voucher = txn`.
2. **`khataapp/views_payables.py` & `khataapp/urls.py`**:
   - Added `approve_payment_view` and `reject_payment_view` endpoints (`suppliers/payments/<int:payment_id>/approve/` and `/reject/`).
3. **Verification**:
   - `test_05_supplier_payment_approve_idempotent_and_single_gl`: PASSED
   - `test_06_create_supplier_advance_and_two_partial_refunds_unique_gl`: PASSED (2 partial refunds against the same advance produce 2 distinct GL vouchers).
