# STEP 11B — STAGE 1 DESIGN REFINEMENT REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production` (`b05a93ef8d6acca6162723ca9bbe6fb4961427f2`)  
**Date:** 2026-11-28  
**Mode:** Stage 1 Design Refinement Only (Zero Code, Zero Migrations, Zero DB Writes)

---

## 1. Summary of All 12 Safeguards Incorporated

| # | Safeguard Requirement | Refined Architecture Solution | Updated Location |
|---|---|---|---|
| **1** | **Cumulative Invoice Qty Accounting** | `Remaining_Billable = Accepted (across linked GRNs) - Prior_Active_Bills - Posted_Debit_Notes`, normalized via `ProductUnit` and rejecting billed rejected/damaged/hold qty. Fixes `accept_grn` line `515` fulfillment calculation. | `STEP11B_IMPLEMENTATION_PLAN.md` (§11B-1) |
| **2** | **Safe Line-Level Matching Identity** | Deterministic fallback `grn_item_id -> po_item_id -> unambiguous product_id (count == 1)`; flags duplicate-SKU ambiguity and cleanly handles `product=None` without `AttributeError`. | `STEP11B_IMPLEMENTATION_PLAN.md` (§11B-1) |
| **3** | **Configurable, Auditable Tolerance Policies** | Reuses `core_settings.SettingDefinition` / `SettingValue` / `SettingHistory` (`procurement.match_tolerance_policy`) with separate rules for qty, rate, **strict GST rate %** vs tax amount rounding, freight, and header round-off; frozen into `ThreeWayMatch.match_tolerance_snapshot`. | `STEP11B_IMPLEMENTATION_PLAN.md` (§11B-1, §11B-5) |
| **4** | **Single Authoritative Financial Owner** | `accept_grn` owns Stock IN (`procurement.GoodsReceiptNote`); `approve_and_post_financials` owns Purchase GL (`procurement.PurchaseInvoice`). `post_invoice` guards Step 10/11-linked POs to prevent duplicate `commerce.Invoice` GL/Stock; `approve_purchase_draft` feeds `PurchaseInvoice`. | `STEP11B_IMPLEMENTATION_PLAN.md` (§11B-2) |
| **5** | **Atomicity & Idempotency** | Deterministic `select_for_update()` row locking (`Order`, `PurchaseInvoice`, `GRN`, `ThreeWayMatch`, `SupplierPayment`), `is_posted` / `is_locked` deletion/edit protection, `idempotency_key` across all payment/adjustment flows. | `STEP11B_IMPLEMENTATION_PLAN.md` (§11B-2, §11B-5) |
| **6** | **Payment-Hold Rules Preserving Advances/Partials** | Allows unallocated `SupplierPayment(is_advance=True)` and approved partial bills up to open bill balance; blocks bill payments/adjustments targeting held/unposted mismatches. | `STEP11B_IMPLEMENTATION_PLAN.md` (§11B-3) |
| **7** | **SoD Role Separation & Audit Trail** | Enforces Phase 11A `authorize_user_permission` + multi-user `creator != resolver != poster` (`receiver != inspector`, `payment maker != checker`), sole-owner/superuser explicit override flags, and full user/timestamp audit trail. | `STEP11B_IMPLEMENTATION_PLAN.md` (§11B-4) |
| **8** | **Backward-Compatible Existing Data Handling** | Case-insensitive `Order.status` handling (covering live DB uppercase `PAID/PARTIAL/PENDING/CANCELLED` & lowercase enums); `"approved"` added to `PurchaseInvoice.Status.choices` for row `id=26`; `goods_receipt_note` FK preserved beside `MatchGRNLink`. | `STEP11B_IMPLEMENTATION_PLAN.md` (§1, §11B-5) |
| **9** | **Read-Only Reconciliation of `TXN 805–810`** | Verified all 6 orphaned vouchers (`2026-11-26`, `owner=320`, `Party 278`, `reference_id IN {2,5,10,14,18,22}`, `₹36,000` `DR PURCHASE / CR PARTY_278`). Documented strictly read-only diagnostic check + no automatic deletion/reversal. | `STEP11B_IMPLEMENTATION_PLAN.md` (§3) |
| **10** | **Verified Model Choices & Live Enums** | Checked exact `choices`, `max_length`, and live DB distinct values across `PurchaseInvoice`, `ThreeWayMatch`, `MatchDiscrepancy`, `Order`, `SupplierPayment`, `ReturnNote`, `SettingDefinition`. | `STEP11B_IMPLEMENTATION_PLAN.md` (§1) |
| **11** | **Migration Review** | Documented dependencies (`procurement/0013`, `khataapp/0019`, `ledger/0006`), `owner` isolation, zero normalized invoice collisions (`0` duplicates in DB), non-destructive rollback, and zero historical value rewrites. | `STEP11B_IMPLEMENTATION_PLAN.md` (§11B-5) |
| **12** | **Before/After Invariant Tests** | Added explicit pre/post conservation assertions across GL, GST buckets, Stock, Batches, Advance Balances, Payment Holds, ReturnNotes, and atomic rollbacks. | `STEP11B_ACCEPTANCE_TEST_PLAN.md` (§1.4) |

---

**Next Action:** Stopped at end of Stage 1 Design Refinement. Awaiting explicit user approval before beginning Stage 2 (`11B-1` to `11B-6`).
