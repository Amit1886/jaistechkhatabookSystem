# BILLENTRA — FAST-TRACK REMAINING ROADMAP AUDIT (STEP 11B REMAINING + STEPS 12–16)

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production` (`b05a93ef8d6acca6162723ca9bbe6fb4961427f2`)  
**Primary DB:** `db.sqlite3` (SHA-256 `4c7d3fc6c7263068a145c361765acfffc7f9a9c6be5926f100b4030055ac59cd`, `PRAGMA integrity_check = ok`, Ledger balanced `3397497.72 == 3397497.72`)  
**Audit Mode:** STRICT READ-ONLY

---

## 1. Actual Repository State & Previous Accepted Work
- **Phase 11A:** Closed with documented exceptions.
- **Phase 11B-1 (3-Way Matching):** Accepted (`31/31` tests passing on isolated DB).
- **Phase 11B-2 Subphase 1 (Single GL/Stock Ownership):** Accepted (`12/12` tests passing).
- **Phase 11B-2 Subphase 2 (Idempotency, Atomicity & Concurrency):** `CONDITIONAL` (`8/8` Subphase 2 tests + `51/51` combined suite passing; live PostgreSQL `SELECT ... FOR UPDATE` and full interactive browser flows remain environment-dependent).

---

## 2. Existing vs Missing Functionality Inventory (Phase 11B Remaining & Steps 12–16)

| Step | Existing Functionality | Missing Functionality | Dependencies | Risk | Recommended Implementation Sequence |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **11B-3 / 11B-4 / 11B-5** | `commerce.Stock`, `ProductBatch`, `StockLedger`, `SupplierPayment`, `SupplierAdvanceAdjustment`, `SupplierAdvanceRefund`, `ReturnNote`, `ledger/services/concurrency.py` | Stock Source-of-Truth sync (`Stock.quantity` vs `StockLedger` vs `ProductBatch`), historical voucher reconciliation (805–811, StockLedger 209–216), DB-level unique constraints (Phase 11B-5 migrations), RBAC/SoD enforcement on payment holds & adjustments | Phase 11B-2 Subphase 2 | **High** (inventory drift & duplicate GL if constraints missing) | **Batch 1:** Phase 11B-3/4/5 (Stock sync, RBAC/SoD, DB constraints) |
| **12. Invoice-wise Stock Traceability** | `procurement.GoodsReceiptNote`, `GoodsReceiptItem`, `ProductBatch`, `PurchaseInvoice`, `ledger.StockLedger`, `commerce.Order`, `commerce.Invoice`, `ledger.ReturnNote` | End-to-end traceability query/service & UI linking `Supplier → PO → GRN → PurchaseInvoice → StockLedger → ProductBatch → Sale Invoice → ReturnNote → LedgerTransaction` | Batch 1 (Stock Source-of-Truth) | **Medium** (batch-to-sale-invoice linkage) | **Batch 2:** Step 12 + Product Pricing |
| **Product Pricing (Basic / Adv / Super Adv)** | `commerce.Product`, `products.ProductPriceRule`, `procurement.SupplierProductPriceSlab`, `SupplierPriceHistory` | Unified Basic Mode UI/API (Purchase cost, Selling price, Profit, Gross Margin %, Markup %), Advanced (GST incl/excl, discount, freight, landed cost, min selling price), Super Advanced (batch-wise cost, customer-wise price, margin targets, approval rules) | `commerce.Product`, `products.ProductPriceRule` | **Medium** (breaking existing POS/Order price calculation) | **Batch 2:** Step 12 + Product Pricing |
| **13. Sales-based Supplier Settlement** | `khataapp.SupplierPayment`, `SupplierAdvanceAdjustment`, `SupplierAdvanceRefund`, `ReturnNote`, `PaymentCommitment` | Sales-triggered supplier due calculation, invoice-wise settlement engine, return/debit-note auto-offset, settlement rules & accounting posting | Step 12 (Invoice-wise traceability) | **High** (accounting accuracy & partial payment/return math) | **Batch 3:** Step 13 |
| **14. Partner Ecosystem & Commission** | `commission.CommissionRule`, `CommissionPayout`, `CommissionScheme`, `hierarchy.AgentCustomerAssignment`, `khataapp.ReferralRecord`, `FieldAgent` | Multi-tier hierarchy rollup (National/State/District/Distributor/Sales Partner/Referral) reusing existing `CommissionRule`/`AgentCustomerAssignment`, approval & payout GL workflow, fraud/self-referral guards | `commission`, `hierarchy`, `ledger` | **Medium-High** (commission fraud & tenant isolation) | **Batch 4:** Step 14 |
| **15. Reports, Universal Search, QR & Barcode** | `reports` app, `scanner_config` (`ScannerConfig`, `ScanEvent`), `printer_config` (`PrinterConfig`, `PrintTemplate`, `PrintRenderLog`), `pos` (`POSTerminal`, `POSSession`) | Global clickable records + history drawer + center detail popup + back navigation; unified Barcode/QR generation (manual & auto-generated), printable labels via `printer_config`, real-time POS/Add Order scan integration via `scanner_config` | Steps 12–14 | **Low-Medium** (UI/JS integration & label printing) | **Batch 5:** Step 15 |
| **16. Final Integration, Testing & Production Verification** | `khatapro.test_settings`, `tests_step11b1_matching.py`, `tests_step11b2_subphase1_ownership.py`, `tests_step11b2_subphase2_idempotency.py` | Full end-to-end integration suite, PostgreSQL concurrency verification, full authenticated Playwright/browser suite, production readiness sign-off | Batches 1–5 | **High** (release gate) | **Batch 6:** Step 16 |

---

## 3. Migration Requirements
- **Phase 11B-5:** Unique partial/composite constraints on `(reference_type, reference_id)` in `LedgerTransaction` and `StockLedger`, plus `idempotency_key` uniqueness where applicable.
- **Steps 12–15:** Prefer reusing existing fields (`ProductBatch`, `ProductPriceRule`, `CommissionRule`, `CommissionPayout`, `ScannerConfig`, `PrintTemplate`) and `metadata` JSON fields where possible; add migrations only for explicit foreign keys (e.g., `StockLedger` batch/invoice link if missing, or settlement batch header).

---

## 4. Consolidated Test Strategy
Reuse existing isolated test DB (`BILLENTRA_TEST_RUN_ID=phase11b1`, `khatapro.test_settings`) and existing suites (`tests_step11b1_matching.py`, `tests_step11b2_subphase1_ownership.py`, `tests_step11b2_subphase2_idempotency.py`):
1. **Backend & Accounting Invariants:** Single test runner per batch verifying `LedgerTransaction` debit == credit, `StockLedger` == `Stock.quantity`, tenant isolation, RBAC/SoD, and idempotency.
2. **Product Pricing & Barcode/QR:** Unit + integration tests for Basic/Advanced/Super-Advanced margin/markup math, auto-barcode generation, and POS/Order scan lookup.
3. **PostgreSQL Concurrency:** Run `TransactionTestCase` multi-threaded barrier tests against PostgreSQL in CI/staging.
4. **Frontend Authenticated Browser Tests:** Playwright headless Chromium suite covering Desktop (`1280x800`), Tablet (`768x1024`), and Mobile (`390x844`) with console/network/pageerror assertions.

---

## 5. Recommended Grouped Implementation Sequence (6 Batches)
1. **Batch 1 (Phase 11B-3/4/5):** Stock Source-of-Truth sync, historical voucher reconciliation design/closure, RBAC/SoD on payment holds & adjustments, and Phase 11B-5 DB constraints.
2. **Batch 2 (Step 12 + Product Pricing):** Invoice-wise stock traceability (`Supplier → PO → GRN → Invoice → Stock → Batch → Sale → Return → Ledger`) + Basic/Advanced/Super-Advanced Product Pricing.
3. **Batch 3 (Step 13):** Sales-based Supplier Settlement engine (dues, invoice-wise settlement, returns/debit notes, partial payments, advances).
4. **Batch 4 (Step 14):** Partner Ecosystem & Commission (hierarchy rollup, approval/payout, fraud prevention, reconciliation).
5. **Batch 5 (Step 15):** Reports, Universal Search, Clickable Records/Drawers, QR & Barcode (manual/auto, printable labels, POS/Order real-time scan).
6. **Batch 6 (Step 16):** Final Integration, PostgreSQL Concurrency, Full Browser Verification & Production Sign-off.

**Estimated Complexity:** Medium-High overall; grouping into 6 batches minimizes redundant audits and keeps each batch testable in a single verification pass.

**Next Recommended Scope:** Authorize **Batch 1 (Phase 11B-3/4/5)**.
