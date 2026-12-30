# BILLENTRA BATCH 2 — MIGRATION REPORT

- **New Migration:** `commerce/migrations/0027_product_base_unit_conversion_and_more.py`
  - Adds 12 pricing fields to `commerce.Product` with safe defaults.
  - Creates `ProductPriceHistory` and `CustomerProductPrice`.
- **Isolated Test DB:** Applied cleanly during `tests_batch2_pricing_and_traceability` run. Primary `db.sqlite3` was not modified.