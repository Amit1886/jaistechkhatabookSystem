# STEP 11B — ACCEPTANCE TEST PLAN

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Execution Policy:** Execute ONLY under isolated `khatapro.test_settings` (never primary `db.sqlite3`). Phase 11B execution awaits explicit Stage 2 user approval.

---

## 1. Automated Backend & Accounting Test Cases (Mandatory Matrix)

### 1.1 Matching & Tax/Discount/Freight Suite
1. **Exact 3-Way Match:** PO == GRN accepted == `PurchaseInvoice` (excl GST) -> `MATCHED`, `0` discrepancies, `net_variance == 0`, GL posts cleanly.
2. **Partial Receipt & Remaining Balance:** PO 100 -> GRN-1 accepts 60 -> Bill for 60 -> `MATCHED`; Bill for 70 -> `QUANTITY_MISMATCH` (`10` excess over accepted).
3. **Multiple GRNs -> 1 Consolidated Bill:** PO 100 -> GRN-1 (60) + GRN-2 (40) -> Bill for 100 linked via `MatchGRNLink` -> `MATCHED`.
4. **Multiple Partial Bills -> Overbilling Prevention:** GRN accepts 100 -> Bill-A (60) matches -> Bill-B (40) matches -> Bill-C (10) -> **`QUANTITY_MISMATCH` / `OVER_INVOICED`** (never repeats `PO 481 / GRN 42` 28-vs-6 bug!).
5. **Underbilling & Missing Items:** GRN accepts 100 across 2 items -> Bill includes only 1 item (`qty 40`) -> flags under-invoiced / unbilled PO item explicitly.
6. **Wrong Price & Tolerance:** Within +/-2% (if configured) vs `> +2%` (`PRICE_MISMATCH` hold + actual signed `price_variance` populated) vs price reduction (`< -2%` flagged accurately).
7. **Wrong GST Rate / Tax-Inclusive Regression (`INV-SUPP-TAX-ERR`):** PO 0% vs Bill 18% GST -> **`TAX_MISMATCH`** (`MatchDiscrepancy(TAX_RATE)`), `tax_variance == 1080.00`, blocks GL posting; GST-inclusive unit rate (`₹118` incl 18% = `₹100` base + `₹18` GST) matches PO `₹100 + 18%` cleanly.
8. **Discount & Freight Mismatches:** Missing PO header/item discount and unagreed bill freight charge each generate explicit discrepancies and block auto-match.
9. **Rejected / Damaged / Hold Quantity Billing:** Billing for rejected/damaged/hold GRN units (`received=10, accepted=6, rejected=2, damaged=2`, billed `10`) fails with clear explanation of accepted vs rejected units.
10. **Unordered Item (`product` set AND `product=None`):** Fails cleanly with `QUANTITY` discrepancy — zero `AttributeError`.
11. **Duplicate Invoice & Supplier Mismatch:** Normalized duplicates (`INV/001`, `inv 001`, `INV-001`) under same `(owner, supplier)` blocked; same invoice number under **Tenant B** succeeds; invoice supplier != PO supplier rejected.
12. **Rounding & Unit Conversion:** `+/- ₹0.50` invoice rounding absorbs cleanly into Round-Off (`abs <= ₹1.00`, GL `DR == CR`); `1 Box = 12 Pcs` via `ProductUnit` matches `12 Pcs` accepted GRN.

### 1.2 GL Posting, Idempotency & Downstream Sub-Ledgers
13. **Exactly-Once Purchase GL & No Double Stock:**
    - `accept_grn` creates `StockLedger(IN)` once + zero GL.
    - `approve_and_post_financials` creates **1** `LedgerTransaction(PURCHASE_INVOICE, reference_type="procurement.PurchaseInvoice")` with rate-wise `INPUT_GST_<rate>` bucket + zero extra `StockLedger`.
    - Creating/approving AR-CSSPS `PurchaseDraft` does NOT create both an auto-posted `commerce.Invoice` and a second `PurchaseInvoice` GL voucher.
14. **Atomic Rollback & Concurrent Retry Safety:** Simulated DB error mid-`approve_and_post_financials` rolls back `is_posted` and `LedgerTransaction` completely; concurrent thread calls (`TransactionTestCase` or sequential duplicate calls) produce strictly **1** `LedgerTransaction`.
15. **Closed Financial Period & Immutability:** Bill dated inside `FinancialPeriod(CLOSED)` fails safely; editing or deleting a posted `PurchaseInvoice` / `ThreeWayMatch` is blocked.
16. **Payment Hold, Partial Payment, Advance Knock-Off & Return/Debit Note:**
    - Payment / `SupplierAdvanceAdjustment` against held/unposted bill fails; explicit `is_advance=True` remains allowed; partial payment after confirmation updates `PurchaseInvoice.paid_amount` & `payment_status='partially_paid'`.
    - Financial-only `ReturnNote(DEBIT, adjust_stock=False)` against `PurchaseInvoice` reverses AP + Input GST **without** deducting `StockLedger`; physical `ReturnNote(DEBIT, adjust_stock=True)` deducts stock + reverses GL cleanly and blocks exceeding billed qty across repeated returns.

### 1.3 Security, Tenant Isolation & SoD
17. **Cross-Tenant Isolation:** Tenant B blocked (`403`/`404`) from Tenant A `PurchaseInvoice`, `PurchaseDraft` (OCR/JSON/Voice), `GRN`, `ThreeWayMatch`, `SupplierPayment`, `ReturnNote`.
18. **Sub-User, APGS, ABAC & Explicit Deny:** Sub-users (via `parent` & `TenantMembership`) with valid permissions pass; explicit APGS `DENY` or ABAC `deny` (e.g. amount limit) returns `403` even if role allows.
19. **SoD Enforcement:** In multi-user tenant, invoice creator (`created_by`) cannot self-resolve exceptions or self-post GL (`403 PermissionDenied`); exception resolver (`resolved_by`) cannot self-post if distinct; GRN receiver cannot inspect own GRN; payment maker cannot approve own disbursement; audit trail retains `created_by`, `resolved_by`, `posted_by`, timestamps, tolerance snapshot, and justification notes.

### 1.4 Mandatory Before/After Financial & Inventory Invariant Tests (Safeguard #12)
20. **Pre-Action vs Post-Action Inventory & GL Conservation Assertions:**
    - **Before/After `perform_match` & `resolve_exception`:** Capture `LedgerTransaction.count()`, `LedgerEntry.sum(debit)`, `LedgerEntry.sum(credit)`, `StockLedger.count()`, `commerce.Stock.quantity`, `ProductBatch.available_quantity`, `Party` GL balance, and `Order.due_amount` -> assert **exact delta `= 0` across ALL GL and inventory tables** during bill entry, matching, failed matching, and exception resolution.
    - **Before/After `approve_and_post_financials` (Positive & Retry/Failure):** Assert `StockLedger.count()`, `commerce.Stock`, and `ProductBatch` have **delta `= 0`**; assert `LedgerTransaction` increments by **strictly `+1`** (`DR == CR`, `PURCHASE + INPUT_GST_<rate> + FREIGHT/ROUND_OFF == invoice_total`, `PARTY` credit `== invoice_total`); assert retries/re-posts cause **`delta = 0`**; assert simulated DB error inside `sync_gl_transaction` restores pre-test DB counts **100% unchanged**.
    - **Before/After `SupplierPayment` / `SupplierAdvanceAdjustment`:** Held-bill payment attempt -> **delta `= 0`** across `SupplierPayment`, `Order.due_amount`, `PurchaseInvoice.paid_amount`, `LedgerTransaction`, and `advance_balance`; valid advance (`is_advance=True`) & approved-partial-bill payment -> assert `advance_balance`, `PurchaseInvoice.paid_amount`, and balanced `LedgerTransaction` conserve exact rupee totals down to `0.01`.
    - **Before/After `ReturnNote(DEBIT)`:** `adjust_stock=False` (rate/GST note) -> assert `StockLedger` / `Stock` / `ProductBatch` **delta `= 0`** while GL reverses exact `PARTY` / `PURCHASE` / `INPUT_GST`; `adjust_stock=True` -> assert exact `StockLedger(OUT)` + `Stock` + `ProductBatch` deduction equals returned qty alongside balanced GL reversal.
    - **Before/After Migration Compatibility & Live-DB Guard:** Verify isolated test suite never touches `db.sqlite3` (`SHA-256` identical before & after), historical `PurchaseInvoice id=26..29` statuses/amounts remain readable, and `805..810` orphaned voucher audit check runs read-only without mutating any row.

### 1.5 Frontend & Authenticated Browser Verification (Playwright, Targeted Phase 11B Screens)
21. Verify authenticated rendered matching dashboard (`procurement:three_way_match_dashboard`), match detail (`match_detail`), exception queue (`exception_queue`), and payables pages at Desktop (`1440px`), Tablet (`768px`), and Mobile (`390px`) with zero JS console/page errors, proper role-based button hiding/disabling on SoD holds, validation/error/success feedback, preserved base shell layout, and clean GET vs POST enforcement.

---

## 2. Planned Execution Commands (After Stage 2 Implementation Only)

```powershell
# Isolated Phase 11B Matching, GL, Payables & SoD Suite
$env:BILLENTRA_TEST_RUN_ID="phase11b"; .\.venv\Scripts\python.exe manage.py test procurement.tests_step11b_matching khataapp.tests.test_p0_security_gap1_gap2 core.tests_phase11a_inspect_security core.tests --settings=khatapro.test_settings -v 2

# Mandatory Enterprise Core RBAC/ABAC/Audit Regression Gate
$env:BILLENTRA_TEST_RUN_ID="phase11b"; .\.venv\Scripts\python.exe manage.py test enterprise_control.tests_abac enterprise_control.tests_permission_precedence enterprise_control.tests_security_audit --settings=khatapro.test_settings --keepdb -v 2
```

*(Note: Previously registered external exceptions `EX-11A-01` and `EX-11A-02` remain tracked separately in `KNOWN_LIMITATIONS_AND_EXTERNAL_DEPENDENCIES.md`.)*
