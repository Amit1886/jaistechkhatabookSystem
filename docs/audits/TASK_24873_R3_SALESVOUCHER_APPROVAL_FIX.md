# TASK 24873-R3 — SalesVoucher Approval Fix
- **Status**: **PASS**
- **Fix**: Restored `approval_status` (`default="approved"`), `approved_by`, `approved_at` on `SalesVoucher` in `commerce/models.py` matching `0030_salesvoucher_approval.py`.
- **Verification**: `test_sales_voucher_tenant_isolation` passed in `task-30341` (`Ran 8 tests in 18.857s — OK`).
