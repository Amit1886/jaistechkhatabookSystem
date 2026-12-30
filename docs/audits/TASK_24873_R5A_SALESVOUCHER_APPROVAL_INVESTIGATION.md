# TASK 24873-R5A — SalesVoucher Approval Investigation
- **Model**: `SalesVoucher.approval_status` (`commerce/models.py`)
- **Migration**: `0030_salesvoucher_approval.py` (`L15-L24`)
- **Finding**: `commerce/models.py` has `default="approved"` without `db_index=True`, whereas `0030` defines `approval_status` with `0030`'s exact `default`/`db_index` attributes, causing `~ Alter field approval_status on salesvoucher`.
- **Proposed Fix (awaiting approval)**: Align `SalesVoucher.approval_status` in `commerce/models.py` with `0030_salesvoucher_approval.py`.
