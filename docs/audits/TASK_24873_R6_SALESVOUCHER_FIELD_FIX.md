# TASK 24873-R6 — SalesVoucher Field Fix
- **Status**: **PASS**
- **Fix**: Aligned `SalesVoucher.approval_status` (`max_length=12`, `default="pending"`, `db_index=True`, `choices=[("pending", "Pending"), ("approved", "Approved")]`) in `commerce/models.py` with `0030_salesvoucher_approval.py`.
- **Verification**: Discrepancy eliminated from `makemigrations commerce --check --dry-run` (`task-30471`).
