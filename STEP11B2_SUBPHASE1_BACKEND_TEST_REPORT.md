# STEP 11B-2 — SUBPHASE 1: BACKEND TEST REPORT

**Execution Date:** 2026-11-28  
**Settings Module:** `khatapro.test_settings`  
**Isolated Test Database:** `BILLENTRA_TEST_RUN_ID=phase11b1` (`C:\Users\hp\AppData\Local\Temp\billentra-isolated-tests\django-test-phase11b1.sqlite3`, `--keepdb`)  
**Command Executed (Post-Final Edit):**
```powershell
.venv\Scripts\python.exe manage.py test procurement.tests_step11b2_subphase1_ownership procurement.tests_step11b1_matching --settings=khatapro.test_settings --keepdb -v 2
```
**Result:** `Ran 43 tests in 103.128s — OK` (`Exit Code: 0`, `Failures: 0`, `Errors: 0`, `Skipped: 0`)

---

## 1. Subphase 1 Ownership Suite (`procurement.tests_step11b2_subphase1_ownership`)

All **12 / 12** ownership tests passed on the post-final-edit run:

| Test Method | Verified Behavior | Status |
|---|---|---|
| `test_01_grn_accept_posts_physical_stock_only_zero_gl` | `accept_grn()` posts `StockLedger` (`reference_type="procurement.GoodsReceiptNote"`, `quantity_in=8.00`) + `ProductBatch.available_quantity=8.00`; 0 GL `LedgerTransaction` created | PASS |
| `test_02_purchase_invoice_approval_posts_financial_gl_only_zero_stock` | `approve_and_post_financials()` posts 1 balanced `LedgerTransaction` (`reference_type="procurement.PurchaseInvoice"`, `total_debit == total_credit == pinv.invoice_total`), `pinv.status == "approved"`; 0 new `StockLedger` rows | PASS |
| `test_03_post_invoice_skips_gl_and_stock_when_po_has_grn` | `captureOnCommitCallbacks(execute=True)` + direct `post_invoice(inv.id)` safely skips PO linked to GRN (0 `commerce.Invoice` GL/Stock) | PASS |
| `test_04_post_invoice_skips_when_po_has_purchase_invoice` | `post_invoice()` skips PO linked to `PurchaseInvoice` | PASS |
| `test_05_post_invoice_skips_when_po_has_purchase_draft` | `post_invoice()` skips PO linked to `PurchaseDraft` | PASS |
| `test_06_approve_purchase_draft_routes_to_purchase_invoice_without_commerce_invoice` | `approve_purchase_draft()` creates `Order` + `PurchaseInvoice(DRAFT)` with metadata routing; 0 `commerce.Invoice`, 0 GL, 0 Stock; `AITrainingLog` updated cleanly | PASS |
| `test_07_legacy_standalone_commerce_purchase_invoice_still_posts` | Standalone legacy `PURCHASE` order (no GRN/`PurchaseInvoice`/`PurchaseDraft`) still posts GL + Stock IN via `commerce.Invoice` | PASS |
| `test_08_sales_invoice_gl_and_stock_posting_preserved` | `SALE` invoice continues normal GL (`sales_invoice`) and Stock `OUT` posting | PASS |
| `test_09_cross_tenant_ownership_isolation_across_posting_paths` | Rejects cross-owner GRN `ValidationError`, blocked `PurchaseInvoice.Status.DUPLICATE`, and cross-owner `post_invoice` party mismatch | PASS |
| `test_10_ui_views_grn_accept_zero_accepted_and_repeat_post_match_messages` | Verifies 0-accepted GRN rejected warning without false stock toast, Hinglish UI banners/modals, repeat POST idempotent info toasts (`StockLedger=1`, `LedgerTransaction=1`), and Tenant B HTTP 404 isolation | PASS |
| `test_11_non_mutation_of_unrelated_ledgers_and_atomic_counts` | End-to-end `PurchaseDraft -> approve -> GRN -> Match -> approve_and_post_financials` produces exact `+1 StockLedger (GRN)`, `+1 LedgerTransaction (PurchaseInvoice)`, 0 `commerce.Invoice`, 0 `SupplierPayment`/`ReturnNote` mutations | PASS |
| `test_12_product_batch_and_repeat_service_call_no_duplicate_effect` | Repeat `accept_grn()` & `approve_and_post_financials()` service calls maintain 1 batch, 1 `StockLedger`, 1 `LedgerTransaction` | PASS |

---

## 2. Phase 11B-1 Regression Suite (`procurement.tests_step11b1_matching`)

All **31 / 31** existing matching calculation & view tests passed alongside the Subphase 1 changes (`test_01_exact_three_way_match` through `test_31_multi_grn_http_post_view`), confirming full backward compatibility with three-way matching calculations, line identities, unit conversions, GST slabs, tolerance policies, debit notes, and view rendering.
