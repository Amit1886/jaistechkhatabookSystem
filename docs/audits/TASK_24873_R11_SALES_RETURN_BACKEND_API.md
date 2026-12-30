# TASK 24873-R11 — Sales Return Backend & API

- Views: `sales_return_list`, `sales_return_create`, `sales_return_detail`, `sales_return_action` (POST-only), `sales_return_print`.
- APIs: `sales_return_api_list` (`/commerce/api/sales-returns/`), `sales_return_api_detail` (`/commerce/api/sales-returns/<id>/`).
- Validates remaining eligible quantity against `OrderItem.quantity` and invoice amount.
