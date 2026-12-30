# STEP 11B-2 — SUBPHASE 2: ACCEPTANCE TEST PLAN

**Project:** JaisTech ERP / Billentra  
**Scope:** Automated Acceptance Plan for **Subphase 2 (Idempotency, Atomicity & Concurrency)** and **Universal Barcode Integration** (To Be Executed ONLY Upon Implementation Authorization)  
**Test DB Isolation Rule:** All tests MUST run exclusively under `--settings=khatapro.test_settings` (`BILLENTRA_TEST_RUN_ID=phase11b2`), never mutating primary `db.sqlite3`.

---

## Part 1 — Concurrency, Idempotency & Immutability Tests (`procurement/tests_step11b2_subphase2_concurrency.py`)

1. **`test_sqlite_and_pg_concurrent_approve_and_post_financials_single_gl`:** Spawn concurrent worker threads calling `approve_and_post_financials()` on the same matched `ThreeWayMatch`; assert **strictly 1** `LedgerTransaction` created, zero unhandled `database is locked` failures under bounded retry, and balanced entries.
2. **`test_sqlite_and_pg_concurrent_accept_grn_single_stock`:** Spawn concurrent threads calling `accept_grn()` on the same inspected GRN; assert **strictly 1** `StockLedger(IN)` set, `ProductBatch.available_quantity` incremented once, `commerce.Stock.quantity` incremented once (no lost update), and `Product.stock` synchronized.
3. **`test_concurrent_perform_match_creates_at_most_one_three_way_match`:** Concurrent `perform_match()` calls for a new `PurchaseInvoice` never create duplicate `ThreeWayMatch` rows.
4. **`test_concurrent_approve_purchase_draft_creates_single_order_and_pinv`:** Concurrent `approve_purchase_draft()` calls produce strictly 1 `Order` + 1 `PurchaseInvoice(DRAFT)` and reject `REJECTED`/`FAILED` drafts.
5. **`test_post_invoice_and_post_return_note_atomic_rollback_on_stock_failure`:** Simulate `sync_stock_ledger` failure inside legacy `post_invoice()` and `post_return_note()`; assert outer `transaction.atomic()` rolls back `LedgerTransaction` (0 partial GL without Stock).
6. **`test_schedule_on_commit_failure_surfaces_telemetry`:** Simulate failure in `on_commit` posting callback; verify structured error logging/status recording (`status=failed` / telemetry log) instead of silent disappearance.
7. **`test_immutability_pre_delete_and_post_save_blocks_posted_records`:** Verify `.delete()` and monetary/qty edits raise `ProtectedError`/`ValidationError` on posted `PurchaseInvoice`, `PurchaseItem`, `ThreeWayMatch(is_posted=True)`, and `GoodsReceiptNote(is_stock_posted=True)`.
8. **`test_supplier_advance_single_gl_and_refund_multi_voucher`:** Verify `create_supplier_advance()` produces 1 clean `LedgerTransaction` (no duplicate sync rewrite), concurrent `approve_supplier_payment()` cannot double-deduct `order.due_amount`, and **two partial refunds via `record_advance_refund()` create TWO separate `Receipt`/`LedgerTransaction` vouchers (`reference_id=refund_record.id`)** without overwriting each other!

---

## Part 2 — Universal Barcode System Tests (`commerce/tests_barcode_system.py`)

9. **`test_manual_product_creation_without_barcode_succeeds`:** Creating a product with empty barcode succeeds with zero friction.
10. **`test_auto_barcode_generation_ean13_and_code128_valid_and_tenant_unique`:** Auto-generated EAN-13 passes Modulo-10 check-digit verification, creates zero collisions within the tenant, and allows identical manufacturer EAN-13 across two separate tenants (`owner_a` vs `owner_b`).
11. **`test_existing_external_barcode_never_silently_overwritten`:** Re-saving or bulk-importing preserves existing manufacturer barcode unless explicitly replaced (logged in `BarcodeAuditLog`).
12. **`test_duplicate_and_inactive_and_unknown_barcode_handling`:** Duplicate barcode within same tenant fails validation cleanly; scanning unknown barcode returns `not_found` and creates `0` new `Product` rows; inactive product returns `inactive` and does not add to cart/order.
13. **`test_multi_unit_and_batch_barcode_resolution`:** Scanning unit-specific barcode resolves `ProductUnit` pack multiplier; scanning `ProductBatch.batch_code` resolves exact batch/lot.
14. **`test_barcode_label_single_multi_and_batch_pdf_generation`:** Renders SVG/PNG labels (`python-barcode` + `qrcode`) + multi-label PDF bytes (`xhtml2pdf`/`reportlab`) for `50x25mm`, `38x25mm`, `A4 40-up`, and `ProductBatch` lot/expiry labels with zero external HTTP calls (`api.qrserver.com` removed).
15. **`test_pos_barcode_checkout_commerce_product_bridge`:** Lookup via `barcode_lookup_api` followed by `POST /api/v1/pos/checkout/` bills the exact matched `commerce.Product` (fixing `BG-01` ID mismatch) and updates quantity cleanly on repeat scan.
16. **`test_tenant_isolation_barcode_lookup_scanner_and_pos_viewsets`:** Tenant B cannot read/edit Tenant A barcodes, `ScannerConfig`, `ScanEvent`, `POSTerminal`, `POSSession`, or `product_edit`/`product_delete` (401/403/404 verified).

---

## Part 3 — Live Playwright & Regression Matrix

17. **Playwright E2E (`Desktop 1440x900`, `Tablet 768x1024`, `Mobile 390x844`):**
    - Manual Product add without barcode + Generate Barcode + Print Single/Batch Label preview modal.
    - Add Order inline scan-to-add & repeat scan increment (verifying normal typing inside Party/Notes fields is uninterrupted, and PC-Busy mode works with zero console errors).
    - POS Terminal scan-to-add, repeat-scan increment, unknown-barcode alert, and offline QR thermal preview.
    - Assert `0` horizontal overflow, `0` JS page errors, `0` console errors, `0` HTTP 5xx/static 4xx, and Tenant B 404 isolation.
18. **Regression & Invariant Gate:** Re-run `tests_step11b1_matching` (31 tests), `tests_step11b2_subphase1_ownership` (12 tests), existing `pos/tests.py`, `selfcheckout/tests.py`, `commerce/tests_product_actions.py`, and re-verify primary `db.sqlite3` `SHA-256` unchanged.
