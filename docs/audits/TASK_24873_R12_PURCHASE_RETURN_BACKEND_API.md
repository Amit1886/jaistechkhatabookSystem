# TASK 24873-R12 — Purchase Return Backend & API

- Views: `purchase_return_list`, `purchase_return_create`, `purchase_return_detail`, `purchase_return_action` (POST-only), `purchase_return_print`.
- APIs: `purchase_return_api_list` (`/commerce/api/purchase-returns/`), `purchase_return_api_detail` (`/commerce/api/purchase-returns/<id>/`).
- Validates remaining eligible quantity against `OrderItem.qty`.
