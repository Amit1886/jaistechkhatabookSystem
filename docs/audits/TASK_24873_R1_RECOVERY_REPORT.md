# TASK 24873-R1 — Recovery Report
- **Status**: **RECOVERED**
- **Root Cause**: `git checkout -- commerce/models.py` reverted `commerce/models.py` to `HEAD`, removing 12 `Product` fields and `DocumentShareLink`/`DocumentShareAudit`.
- **Recovery**: Restored all 12 `Product` fields from `commerce/migrations/0027_product_base_unit_conversion_and_more.py` and `DocumentShareLink`/`DocumentShareAudit` from `0034_documentsharelink_documentshareaudit_and_more.py`.
