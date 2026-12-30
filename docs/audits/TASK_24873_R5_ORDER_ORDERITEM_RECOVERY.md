# TASK 24873-R5 — Order & OrderItem Recovery
- **OrderItem**: Restored `qty` (`DecimalField`), `discount_amount`, `source_description`, `source_discount_amount`, `source_line_total`, `source_product_name`, `source_quotation_item`, `source_tax_percent`, `source_unit` (`PASS`).
- **Order**: `uniq_commerce_order_source_quotation` pending.
