# STEP 11 — COMPREHENSIVE FRONTEND & BACKEND TEST PLAN

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Audit Mode:** Strict Read-Only Design Plan (Execute only after Step 11 implementation begins)  
**Test Frameworks Reused:** Django `TestCase` / `TransactionTestCase` (`python manage.py test`), DRF `APIClient`, Authenticated Two-Tenant Playwright Browser Suite (existing pattern from P0 Frontend Security Verification).

---

## 1. Test Coverage Matrix (All 25 Mandatory Categories)

| # | Test Category | Layer | Key Assertions & Acceptance Criteria |
|---|---|---|---|
| **1** | **Supplier Bill Creation (Manual + Prefill from PO/GRN + OCR Draft)** | Backend + UI | Creating a `PurchaseInvoice` from PO/GRN prefills items, unit, agreed rate, GST%, warehouse; manual & OCR (`InvoiceSource -> PurchaseDraft -> PurchaseInvoice`) create valid linked `PurchaseItem` rows; **zero premature stock change**, **zero premature GL voucher**. |
| **2** | **Duplicate Supplier Invoice Prevention** | Backend + UI | Same `(owner, supplier, invoice_number)` across case/space variants (`SH-884`, `sh 884`, `SH/884`) is blocked cleanly (HTTP 400/409 + Hindi duplicate warning pointing to existing bill); **Tenant B using same bill no `SH-884` for its own supplier succeeds** (strict tenant scoping!). |
| **3** | **Exact 3-Way Match (Green Auto-Confirm Path)** | Backend + Ledger | PO (10 pcs @ ₹100 + 18% GST) == GRN (10 accepted) == Bill (10 @ ₹100 + 18% GST) -> `ThreeWayMatch.status == 'matched'`, `0` discrepancies, confirms cleanly -> posts **1** balanced `LedgerTransaction(PURCHASE_INVOICE)` + updates payable. |
| **4** | **Partial GRN / Multi-GRN vs Single Bill** | Backend + UI | 1 PO for 100 units received via `GRN-1` (60) + `GRN-2` (40); single consolidated Bill for 100 matches cleanly across both GRNs via M2M link; trace card lists both GRNs and both batches. |
| **5** | **Multiple Partial Bills vs Single PO/GRN** | Backend + UI | 1 GRN (100 accepted) matched against `Bill-A` (60) -> status `partially_invoiced`, payable = ₹60-worth; `Bill-B` (40) prefills remaining `40` and closes PO/GRN; attempting `Bill-C` (10) triggers **over-invoiced hold**! |
| **6** | **Rate Increase / Decrease Variance** | Backend + UI | Bill rate > PO rate beyond `2%` creates `MatchDiscrepancy(PRICE)`, sets status `price_mismatch`, **blocks confirmation & payment**. Rate < PO rate logs negative variance (savings) without error block. |
| **7** | **Tax / GST & Tax-Inclusive Mismatch** | Backend + Ledger | **Regression test for verified DB bug (`INV-SUPP-TAX-ERR`):** PO at 5% GST vs Bill at 18% GST MUST fail with `tax_mismatch` and `MatchDiscrepancy(TAX_RATE)` (never `'matched'`). Tax-inclusive entry (`₹118` incl 18% = `₹100` base) matches cleanly without false price alert. |
| **8** | **Over-Billed / Rejected / Unordered Item Detection** | Backend + UI | Billed qty > `accepted_qty` (including billing for `rejected_qty` / `damaged_qty`), missing PO items, and extra unordered items all produce explicit `MatchDiscrepancy` rows and plain Hindi explanations. |
| **9** | **Freight, Discount & Round-Off Handling** | Backend + Ledger | Allowed round-off (`<= ₹1.00`) posts to Round-Off GL with Debit == Credit; extra freight triggers freight hold unless approved; missing PO discount flagged accurately. |
| **10** | **Exception Hold, Debit Note & Revised Bill Resolution** | Backend + Ledger | Resolving via physical return vs financial-only Debit Note: financial Debit Note reduces supplier payable **without deducting warehouse stock**; physical return after acceptance deducts `StockLedger(OUT)` + reverses GL cleanly. |
| **11** | **GL Voucher Idempotency & Double-Posting Guard** | Backend + Ledger | **Zero duplicate GL vouchers:** Running `approve_and_post_financials` twice (including concurrent threads with `TransactionTestCase`) creates **only 1 `LedgerTransaction`**. Automation `PurchaseDraft` approval + Step 11 confirmation NEVER double-post `commerce.Invoice` AND `procurement.PurchaseInvoice`. |
| **12** | **Warehouse Stock & Batch Integrity** | Inventory | Step 11 match, exception resolve, financial posting, and supplier payment **never** mutate `warehouse.Stock`, `ProductBatch`, or `StockLedger` (stock belongs strictly to Step 10 GRN accept & explicit physical `ReturnNote`). |
| **13** | **Payables, Advance Knock-Off & Payment Blocking** | Payables + UI | Confirming bill updates payable balance; existing `SupplierPayment(is_advance=True)` adjusts cleanly via `SupplierAdvanceAdjustment`; paying a **held/blocked bill** is rejected by backend service and disabled in UI. |
| **14** | **Cross-Tenant Isolation & IDOR Negative Tests** | Security (API + UI) | Two independent businesses (`Tenant A` & `Tenant B`): Tenant B attempting GET/POST/Resolve/Confirm/Attachment-Download on Tenant A's `PurchaseInvoice`, `PurchaseDraft`, `ThreeWayMatch`, `PO`, or `GRN` returns controlled **404/403** — **ZERO HTTP 500** (`PurchaseDraftRetrieveAPI` fix verified!). |
| **15** | **RBAC / APGS / ABAC / SoD Enforcement** | Security (Backend + UI) | Staff without `procurement.match.approve_exception` gets 403; clerk who created the PO or inflated Bill **cannot approve their own mismatch exception** (SoD error on backend + hidden/disabled button on UI); ABAC value threshold enforced. |
| **16** | **Closed Financial Period & Post-Lock Immutability** | Accounting Integrity | Attempting to confirm/post a bill dated inside `FinancialPeriod(CloseStatus.CLOSED)` fails gracefully with clear Hindi error; attempting to edit/delete `PurchaseInvoice` or `PurchaseItem` after `is_posted=True` raises immutability error. |
| **17** | **Supplier Portal Strict Isolation** | Portal Security + UI | Supplier A logged into portal sees ONLY its own `PurchaseInvoice` hold/accepted/paid status under Tenant A; cannot access Supplier B or Tenant B records via URL tampering. |
| **18** | **Dashboard Hub Integration & Live Traceability Counts** | Frontend + UI | `#procurement-supplier-master-hub` renders Steps 1–11 flow bar, accurate live counts (Bills Pending Entry, Mismatch Holds, Confirmed Payable), and 1-click drilldown; PO/GRN/Bill/Match/Payment pages all render matching 6-step traceability bar + answer all 13 questions. |
| **19** | **Low-Tech Mobile UX, Bilingual Copy & Browser E2E (Playwright)** | Playwright E2E | Authenticated 2-tenant Playwright verification on Desktop (`1440px`) + Mobile (`390x844`): verify zero horizontal overflow on match cards, zero console/page errors, Hindi/Hinglish plain labels visible, zero raw `PO #<pk>` strings, zero raw Python exceptions, and clean PDF/Image preview modal. |
| **20** | **Global Hover Preview & Fast Cancellation** | Frontend + API | Hovering clickable Supplier/PO/Bill links triggers preview after `250ms` delay (no flicker on rapid mouseout, in-flight request cancelled via `AbortController`), shows loading shimmer, offline retry/fallback state, and `<2KB` JSON response without loading full ledger histories. |
| **21** | **Mobile / Touch Tap Preview** | Playwright Mobile (`390x844`) | On touch viewport (`has_touch=True`), tap-preview sheet opens cleanly on info tap with zero stuck hover tooltips, readable Hindi summary, and clear open-detail CTA. |
| **22** | **Left History Panel (`#billentraHistoryDrawer`) & 24-Entity Coverage** | Backend + Playwright | Clicking Supplier / Product / Customer / Warehouse / Ledger Account opens Left History Panel showing connected orders, GRNs, bills, payments, stock movements, and plain Hindi Q&A across all 24 mapped entity types; paginated timeline loads cleanly without timeout. |
| **23** | **Center Detail Modal (`#billentraDetailModal`) + Dual-Panel Chaining & Back Stack** | Playwright E2E | On Supplier Invoice page: Click Supplier Name (Left Panel opens) -> Click PO in Left Panel (Center Modal opens side-by-side on Desktop without covering Left Panel) -> Click GRN inside PO Modal (Center Modal transitions to GRN with `← Wapas PO` button while Left Panel stays open) -> Back (`←`) restores PO -> Close (`×`) closes cleanly. |
| **24** | **Same-Page State Preservation & Zero Unwanted Reloads** | Playwright E2E | Before opening Left Panel & Center Modal, apply table filter + search text + page 2 + scroll down + type into an unsaved note field; after chaining PO -> GRN -> Back -> Close, verify **URL, filter, search text, page, tab, scrollY, and unsaved input text are 100% preserved** and zero duplicate fetches fired. |
| **25** | **Global Inspect Security, Focus Trap & Accessibility** | Security + A11y | Cross-tenant / low-role / ABAC-restricted / Portal tamper requests on `/api/inspect/{preview,history,detail}/` return controlled 403/404 with zero leaked titles, HTML `data-*` secrets, or shared cache bleed; `Tab` focus remains inside active modal, `Escape` closes top layer & restores focus, ARIA labels present, zero console errors. |

---

## 2. Mandatory Regression Gate (Existing Accepted Steps)

Before Step 11 can ever be signed off in a future implementation phase:
- All existing P0 GAP-1 / GAP-2 security tests (`test_p0_security_gap1_gap2.py`) must remain **100% PASS**.
- Existing Step 9 (PO & Portal Acknowledgment) and Step 10 (GRN & Batch) tests must remain **100% PASS**.
- Existing `enterprise_control` RBAC/ABAC/APGS security audit suites must remain **100% PASS**.
