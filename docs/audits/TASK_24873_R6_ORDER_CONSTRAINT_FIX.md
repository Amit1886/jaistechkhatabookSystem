# TASK 24873-R6 — Order Constraint Fix
- **Status**: **PASS**
- **Fix**: Added `uniq_commerce_order_source_quotation` (`UniqueConstraint(condition=Q(("quotation__isnull", False)), fields=("quotation",), name="uniq_commerce_order_source_quotation")`) to `Order.Meta.constraints` in `commerce/models.py` matching `0031_orderitem_source_description_and_more.py`.
- **Verification**: Discrepancy eliminated from `makemigrations commerce --check --dry-run` (`task-30471`).
