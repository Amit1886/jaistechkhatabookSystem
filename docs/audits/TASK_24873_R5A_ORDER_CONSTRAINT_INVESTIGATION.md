# TASK 24873-R5A — Order Constraint Investigation
- **Model**: `Order` (`commerce/models.py`)
- **Migration**: `0031_orderitem_source_description_and_more.py` (`L80`)
- **Finding**: `models.UniqueConstraint(condition=models.Q(('quotation__isnull', False)), fields=('quotation',), name='uniq_commerce_order_source_quotation')` is present in `0031` but missing from `Order.Meta.constraints` in `commerce/models.py`.
- **Proposed Fix (awaiting approval)**: Add `uniq_commerce_order_source_quotation` to `Order.Meta.constraints`.
