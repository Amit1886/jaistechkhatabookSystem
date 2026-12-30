# STEP 11B — REFINED PHASED IMPLEMENTATION PLAN (STAGE 2 BLUEPRINT)

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Roadmap Alignment:** Step 11 (`STEP11_IMPLEMENTATION_PHASE_PLAN.md`) — **Phase 11B**  
**Phase 11A Status:** Formally CLOSED (`ACCEPTED WITH DOCUMENTED EXCEPTIONS`; Phase 11A `core/services/business_context.py` and `/api/inspect/*` reused untouched)  
**Design Refinement Status:** All 12 Stage-1 Mandatory Safeguards Verified Against Source Models & `db.sqlite3`  
**Authoritative Start Gate:** **STOPPED — Awaiting Explicit User Review & Approval Before Stage 2 Implementation**

---

## 1. Verified Baseline Model Choices, Enums & Constraints (Safeguard #10)

All schema refinements below preserve existing choices, max lengths, and live DB values observed directly in `procurement/models.py`, `commerce/models.py`, `khataapp/models.py`, `ledger/models.py`, `core_settings/models.py`, and `db.sqlite3`:

| Model | Existing Enum / Field | Live Values Observed in `db.sqlite3` | Phase 11B Compatibility Rule |
|---|---|---|---|
| `procurement.PurchaseInvoice.status` | `Status` (`max_length=20`): `draft`, `duplicate`, `posted`, `failed` | `approved` (`1` row, `id=26`), `draft` (`4` rows) | Add `SUBMITTED="submitted"`, `UNDER_MATCH="under_match"`, `MISMATCH_HOLD="mismatch_hold"`, `APPROVED="approved"`, `CANCELLED="cancelled"` alongside existing choices; keep `max_length=20`. |
| `procurement.ThreeWayMatch.status` | `MatchStatus` (`max_length=30`): `matched`, `partially_matched`, `quantity_mismatch`, `price_mismatch`, `tax_mismatch`, `duplicate_invoice`, `over_invoiced`, `over_received`, `pending_grn`, `requires_approval`, `rejected` | `matched` (`3`), `quantity_mismatch` (`2`) | Reuse existing choices cleanly (`tax_mismatch`, `duplicate_invoice`, `over_invoiced`, `partially_matched`, etc. already exist!). |
| `procurement.MatchDiscrepancy.discrepancy_type` | `DiscrepancyType` (`max_length=20`): `quantity`, `price`, `tax_rate`, `freight`, `terms` | `quantity` (`2`), `price` (`1`) | Reuse existing choices (`tax_rate`, `freight`, `terms` already exist!). Keep `remarks` (`max_length=255`) concise and store full bilingual shopkeeper explanation in an additive `TextField` / match summary JSON. |
| `commerce.Order.status` (`order_type='PURCHASE'`) | `STATUS` (`max_length=12`): `pending, accepted, partial, rejected, cancelled, completed, fulfilled` | Both lowercase (`accepted, completed, confirmed, fulfilled, partial, pending, rejected, cancelled`) and uppercase (`PENDING, PARTIAL, PAID, CANCELLED`) from payables service! | **Never** enforce case-sensitive comparison on `Order.status`: all Phase 11B queries and status checks must normalize `.lower()` (`{"cancelled", "rejected"}` etc.). |
| `khataapp.SupplierPayment.status` | `STATUS_CHOICES` (`max_length=25`): `draft, pending_approval, approved, rejected, completed, cancelled` | `completed` (`214`), `cancelled` (`16`) | Preserve all 6 existing statuses verbatim. |
| `ledger.ReturnNote` | `NoteType` (`credit, debit`), `Status` (`draft, posted, cancelled`) | `0` rows | Keep choices intact; relax `invoice` (`commerce.Invoice`) to `null=True, blank=True` and add `purchase_invoice` (`procurement.PurchaseInvoice`, `null=True`) + `adjust_stock` (`BooleanField(default=True)`). |

---

## 2. Sub-Phase Implementation Plan (`11B-1` to `11B-6`)

### **11B-1 — Line-Identity Matching, Cumulative Qty Accounting & Configurable Tolerance Policies**
*Target Files:* `procurement/grn_workflow_service.py`, `procurement/automation_engine.py`, `core_settings` policy seeding helper

1. **Deterministic Line-Identity Matching Hierarchy (Safeguard #2):**
   - Never rely solely on `.filter(product=inv_item.product).first()`.
   - Resolve each `PurchaseItem` to its exact `GoodsReceiptItem` / `OrderItem` using strict order:
     1) Explicit `inv_item.grn_item_id` (verified to belong to one of the linked accepted GRNs),
     2) Explicit `inv_item.po_item_id` matched against `GoodsReceiptItem(po_item_id=...)` across the linked GRNs (aggregating multi-GRN accepted quantities for that `po_item`),
     3) Fallback by `inv_item.product_id` (if `product_id` is non-null) **ONLY** when `count(matching unallocated PO/GRN lines for that product) == 1`. If `inv_item.product_id is None` -> cleanly emit unordered/unlinked item discrepancy (fixes `AttributeError` at `grn_workflow_service.py:641`). If multiple PO lines share the same SKU (`> 1` candidate, e.g. paid + free scheme line) and no `po_item`/`grn_item` is set -> flag `MatchDiscrepancy(QUANTITY/TERMS)` requiring line assignment instead of guessing `.first()`.
2. **Cumulative Invoice Quantity Formula Across Linked GRNs, Prior Bills, Returns & Unit Conversions (Safeguard #1):**
   - Normalize billed quantity to the PO/GRN base unit via `procurement.ProductUnit` (`owner, product, unit_name__iexact`) when `inv_item.unit` differs from `po_item.product.unit`; if unit unknown/unmapped -> flag unit conversion discrepancy rather than comparing raw numbers.
   - For each PO line / GRN line group under `(owner, purchase_order)`:
     - `Total_Accepted_Qty` = `SUM(GoodsReceiptItem.accepted_quantity)` across linked/accepted non-rejected GRNs (`is_stock_posted=True`, `status in {accepted, partially_accepted}`).
     - `Total_Rejected_NonBillable_Qty` = `SUM(rejected_quantity + damaged_quantity + hold_quantity + short_quantity)` tracked transparently for explanation messages.
     - `Previously_Invoiced_Qty` = `SUM(normalized qty of PurchaseItem)` across all other active non-cancelled/non-rejected/non-duplicate `PurchaseInvoice`s (`id != current_invoice.id`) linked to the same PO/GRN line.
     - `Returned_Debit_Note_Qty` = `SUM(ReturnNoteItem.quantity)` across `POSTED` purchase `ReturnNote(DEBIT)` linked to that PO/GRN/invoice (when reducing billable quantity).
     - `Remaining_Billable_Qty` = `max(0, Total_Accepted_Qty - Previously_Invoiced_Qty - Returned_Debit_Note_Qty)`.
     - If `Current_Billed_Base_Qty > Remaining_Billable_Qty`: raise `QUANTITY_MISMATCH` / `OVER_INVOICED` discrepancy explaining accepted qty vs already-billed qty vs rejected/damaged units. Also fix `accept_grn` line `515` to use `accepted_quantity` (or approved net fulfillment) rather than counting rejected items as fulfilled.
3. **Configurable, Auditable Tolerance Policy Engine (Safeguard #3):**
   - Reuse existing `core_settings.SettingDefinition`, `SettingValue`, and `SettingHistory` (`core_settings/models.py:224-288,543`) under key `procurement.match_tolerance_policy` (per-`owner` scoped, defaulting safely if unconfigured):
     - `qty_over_bill_tolerance_pct`: default `Decimal("0.00")` (strict `0%` over-billing).
     - `rate_variance_tolerance_pct`: default `Decimal("2.00")` (`2%` price tolerance; negative variance/savings logged separately as info/negative variance, configurable threshold for negative price drop audit).
     - `rate_variance_max_abs`: optional absolute currency cap (default `None`).
     - `tax_rate_tolerance_pct`: **strict `Decimal("0.00")`** — any GST slab `%` mismatch (`5%` vs `18%`) ALWAYS triggers `TAX_MISMATCH` (`MatchDiscrepancy(TAX_RATE)`).
     - `tax_amount_rounding_tolerance`: configurable GST tax amount tolerance (default `Decimal("0.50")`; tenants may set `0.00` strict or `1.00`, NEVER global hardcoded magic).
     - `freight_tolerance_amount`: default `Decimal("0.00")` above `Order.bill_sundry_total()`.
     - `header_round_off_max`: default `Decimal("1.00")` (configurable `0.00`–`1.00` round-off check; exact difference goes to Round-Off GL line).
     - `under_bill_policy`: distinguish legitimate partial bill (`partially_matched` / `PARTIAL`) vs missing-line hold on full-PO bills.
   - Persist the active policy dictionary onto `ThreeWayMatch.match_tolerance_snapshot` on every `perform_match` execution so audit logs always preserve the exact rules evaluated.
4. **Symmetric Set Difference, Discounts, Freight, Inclusive Tax & Duplicate Invoice Detection:**
   - Check `invoice.supplier_id == po.party_id`, `invoice.order_id in (None, po.id)`, and reject `cancelled`/`duplicate`/`rejected` invoices before matching.
   - Normalize `invoice_number` (`re.sub(r"[^A-Z0-9]", "", raw.upper())`) and check active `(owner, supplier, normalized_invoice_number)` collisions (plus warn on `(supplier, date, total)` proximity) across BOTH `PurchaseInvoice` and legacy purchase `Order`s -> mark `DUPLICATE_INVOICE` if duplicated.
   - Support tax-inclusive vs tax-exclusive line pricing (`is_gst_inclusive`: extract base taxable rate `amount / (1 + gst/100)` before comparing unit rate vs PO base rate).
   - Check item & invoice discounts (`Order.discount_amount` / `PurchaseInvoice.discount_amount`), header freight vs `Order.bill_sundry_total()`, and populate signed `price_variance`, `quantity_variance`, `tax_variance`, and `net_variance` fields directly on `ThreeWayMatch`.

---

### **11B-2 — Authoritative Single GL Posting Owner, Atomicity & Idempotency (Safeguards #4 & #5)**
*Target Files:* `ledger/services/posting.py`, `ledger/signals.py`, `procurement/grn_workflow_service.py`, `procurement/automation_engine.py`, `procurement/models.py`

1. **Authoritative Ownership Boundary (No Duplicate Purchase GL/Stock):**
   - **Stock IN Owner (`PURCHASE`):** `GoodsReceiptWorkflowService.accept_grn()` (`reference_type="procurement.GoodsReceiptNote"`, idempotent via `select_for_update()` + `grn.is_stock_posted` + `sync_stock_ledger`).
   - **Purchase Invoice GL Owner:** `ThreeWayMatchingService.approve_and_post_financials()` (`reference_type="procurement.PurchaseInvoice"`).
   - **Signal Guard on `post_invoice(invoice_id)` (`ledger/services/posting.py:391`):** When `order.order_type == "PURCHASE"` AND `order` has any `GoodsReceiptNote`, `PurchaseInvoice`, or `PurchaseDraft` linkage (`goods_receipt_notes.exists()` / `purchase_invoice_records.exists()` / `automation_purchase_drafts.exists()`), `post_invoice()` MUST skip both `sync_gl_transaction` and `sync_stock_ledger` (`logger.info(...)`), preserving legacy `post_invoice()` **strictly** for standalone direct Commerce purchases with zero Step 10/11 records.
   - **AR-CSSPS Draft Pipeline Alignment (`automation_engine.approve_purchase_draft`):** Create/link `PurchaseInvoice` (status `submitted` / `under_match`) and optionally link PO; stop unconditionally creating a duplicate auto-GL `commerce.Invoice` alongside `PurchaseInvoice(status="posted")` when Step 11 workflow applies.
2. **Double-Entry Tax-Bucket GL & Immutability:**
   - Post `DR PURCHASE` (taxable subtotal net of discounts), `DR INPUT_GST_<rate>` per quantized GST rate bucket (`get_or_create_gst_account(owner, "input", rate)`), `DR FREIGHT_INWARD` / `ROUND_OFF` (if present and approved), and `CR PARTY_<supplier_id>` (`invoice_total`), enforcing `DR == CR` and `abs(credit_party - invoice_total) == 0` within `FinancialPeriod` close check.
   - Prevent deletion (`PROTECT` / model guard) and block edits to financial/item fields on `PurchaseInvoice`, `PurchaseItem`, and `ThreeWayMatch` once `is_posted=True` (preventing new orphaned `LedgerTransaction`s like historical `805..810`).
3. **Atomic Concurrency Locking & Idempotency:**
   - `perform_match`: `@transaction.atomic`, deterministic `select_for_update()` on `(Order, PurchaseInvoice, GoodsReceiptNote...)`, re-uses/updates active non-posted `ThreeWayMatch` for that `PurchaseInvoice` (blocking re-matching if `is_posted=True`).
   - `approve_and_post_financials`: locks `ThreeWayMatch` and `PurchaseInvoice` via `select_for_update()`, returns existing posted match idempotently if `match.is_posted` and `invoice.is_posted`, checks `FinancialPeriod`, and updates `invoice.status = "posted"`, `invoice.is_posted = True`, `invoice.is_locked = True`.
   - Deduplicate `create_supplier_advance` vs `gl_post_supplier_payment` double-trigger by relying on `schedule_on_commit` cleanly (or single commit-safe post) and add `idempotency_key` handling across `process_single_payment`, `process_multiple_bill_allocation`, and `adjust_supplier_advance`.

---

### **11B-3 — Payment-Hold Rules, Legitimate Advances/Partials & Debit Notes (Safeguard #6)**
*Target Files:* `khataapp/services/advanced_supplier_payment_service.py`, `khataapp/views_payables.py`, `ledger/services/posting.py`, `ledger/views.py`

1. **Clean Consolidation:** Remove duplicate `mark_cheque_cleared`/`bounced` definitions in `advanced_supplier_payment_service.py` and duplicate advance view functions (`lines 565-950` vs `978-1365`) in `khataapp/views_payables.py`.
2. **Precise Payment-Hold Gate (Without Breaking Advances or Approved Partials):**
   - **Always Allowed:** Unallocated supplier advances (`is_advance=True`, `order=None`, `purchase_invoice=None`) — advances are cash-to-supplier pre-payments before/independent of bill matching.
   - **Targeted PurchaseInvoice Payment / Advance Knock-Off:** Allowed **ONLY** if linked `PurchaseInvoice` has `is_posted=True` (i.e. `ThreeWayMatch.status == "matched"` or `is_exception_approved == True` and financials posted), and payment/adjustment amount `<= remaining_bill_balance` (`invoice_total - paid_amount - posted_debit_notes`). Partial payments against an approved/posted partial bill (e.g., Bill-1 of ₹6,000 on a ₹20,000 PO while Bill-2 is held!) succeed cleanly up to Bill-1's open balance!
   - **Order-Level (`purchase_invoice=None`) Legacy Payment / Knock-Off:** Check whether `Order` has unposted mismatched `PurchaseInvoice` / `ThreeWayMatch` holds (`status in {quantity_mismatch, price_mismatch, tax_mismatch, duplicate_invoice, over_invoiced, requires_approval}` and `is_exception_approved=False`): compute `blocked_hold_amount` and reject payments encroaching on held bill totals while permitting payments up to verified posted-bill / legacy non-Step-11 payable balances.
3. **Debit Notes / Purchase Returns (`ledger.ReturnNote` + `post_return_note`):**
   - Support linking `ReturnNote(DEBIT)` to `procurement.PurchaseInvoice` (in addition to legacy `commerce.Invoice`).
   - Honor `ReturnNote.adjust_stock`: when `False` (rate/GST/shortage financial Debit Note where stock was never accepted or only price/GST changed), post GL reversal (`DR PARTY`, `CR PURCHASE`, `CR INPUT_GST_<rate>`) **without** touching `StockLedger`; when `True` (physical return of accepted warehouse stock), post `StockLedger(OUT)` + update `ProductBatch.available_quantity` / `Stock` + GL reversal, capping cumulative returns at `<= accepted/billed qty/amount`.

---

### **11B-4 — Segregation of Duties (SoD), Exception Authorization & Audit History (Safeguard #7)**
*Target Files:* `procurement/grn_workflow_service.py`, `procurement/views_grn_workflow.py`, `procurement/automation_api_views.py`, `khataapp/views_payables.py`, `ledger/views.py`

1. **Reuse Phase 11A `core/services/business_context.py` Exclusively:** Replace `owner=request.user` and `_resolve_tenant_owner` gaps in `automation_api_views` (`PurchaseCaptureOCR/Json/Voice`), `views_payables`, `views_purchase_orders`, and `ledger/views` with `resolve_business_owner(request.user)` and `authorize_user_permission(...)` (APGS + `permissions_json` + object-level ABAC deny-wins precedence). Add `@require_POST` on all state-mutating views.
2. **Role Separation & Multi-User Tenant SoD Enforcement:**
   - Determine tenant actor count via `len(resolve_tenant_user_ids(owner))`.
   - **In Multi-User Tenants (`active_users > 1`):**
     - **GRN Inspection:** `inspection_employee_id != grn.receiving_employee_id` (`ValidationError`/`PermissionDenied`).
     - **Exception Authorization (`resolve_exception`):** Requires explicit APGS/ABAC approval permission (`purchase_orders_approve` / `orders_approve`) AND `authorized_by_id != invoice.created_by_id` AND `authorized_by_id != po.assigned_to_id` (if distinct). Written `resolution_notes` mandatory.
     - **Financial Posting (`approve_and_post_financials`):** Requires posting/approval permission; blocks `posted_by_id == invoice.created_by_id` (unless distinct exception reviewer already approved or separate finance role holds explicit permission).
     - **Supplier Payment Checker (`approve_supplier_payment`):** Requires `checker_user_id != payment.created_by_id`.
   - **Sole-Owner / Superuser Exception Override:** When `active_users == 1` (single-shopkeeper account) or explicit superuser break-glass override with written reason, persist `sod_override=True` + full actor/timestamp/notes audit trail inside `ThreeWayMatch.exception_notes` / `metadata` (`AITrainingLog` / audit log preserved).

---

### **11B-5 — Additive Migrations, Dependencies, Constraints, Rollback & Data Compatibility (Safeguard #11)**

| App & Migration | Depends On | Exact Additive Changes | Existing-Data & Rollback Safety |
|---|---|---|---|
| `procurement.0014_step11b_matching_hardening` | `('procurement', '0013_goodsreceiptitem_hold_quantity_and_more')` | **1. `PurchaseInvoice`:** add `normalized_invoice_number` (CharField, default `""`, indexed), `payment_status` (`unpaid,partially_paid,paid`, default `"unpaid"`), `paid_amount`, `subtotal_amount`, `discount_amount`, `tax_amount`, `freight_charges`, `round_off`, `cgst_amount`, `sgst_amount`, `igst_amount` (`Decimal 14,2`, default `0.00`), `due_date` (null=True), `attachment` (FileField null=True), `is_gst_inclusive`, `is_direct_non_po`, `is_posted`, `is_locked` (Boolean default False), `created_by`, `approved_by` (FK User null=True), `approved_at` (DateTime null=True); expand `Status.choices`; add `UniqueConstraint(["owner","supplier","normalized_invoice_number"], condition=Q(normalized_invoice_number__gt="") & ~Q(status__in=["cancelled","duplicate","rejected"]), name="uniq_purchinv_owner_sup_normno")`.<br>**2. `PurchaseItem`:** add `po_item` (`FK commerce.OrderItem null=True`), `grn_item` (`FK GoodsReceiptItem null=True`), `hsn_code` (`default=""`), `discount_amount`, `tax_amount` (`default=0.00`).<br>**3. `MatchGRNLink` & `ThreeWayMatch`:** create `MatchGRNLink(match, goods_receipt)` (`unique (match, goods_receipt)`), add `ThreeWayMatch.match_tolerance_snapshot` (JSON default dict), `explanation_summary` (TextField default `""`), change `ledger_transaction` `on_delete` to `PROTECT` (when null=True) / service delete guard. | Verified against live `db.sqlite3`: `purchase_invoices` has **0** normalized duplicate `(owner, supplier, inv_no)` rows; row `id=26` (`approved`) becomes valid under expanded `Status.choices`; data step populates `normalized_invoice_number`, copies `MatchGRNLink` from existing `ThreeWayMatch.goods_receipt_note`, and marks `id=26` `is_posted=True` without mutating any amount/qty/GL row. Rollback: `migrate procurement 0013`. |
| `khataapp.0020_supplierpayment_purchase_invoice_and_idempotency` | `('khataapp', '0019_supplieradvancerefund_and_more')`, `('procurement', '0014_step11b_matching_hardening')` | **1. `SupplierPayment`:** add nullable `purchase_invoice` (`FK procurement.PurchaseInvoice, null=True, blank=True, on_delete=SET_NULL`), nullable `created_by` (`FK User, null=True, blank=True`), conditional `UniqueConstraint(fields=["supplier", "idempotency_key"], condition=Q(idempotency_key__isnull=False) & ~Q(idempotency_key=""))`.<br>**2. `SupplierAdvanceAdjustment`:** add nullable `purchase_invoice` (`FK procurement.PurchaseInvoice, null=True, blank=True, on_delete=SET_NULL`). | Additive nullable FKs only; verified `0` existing non-null duplicate `idempotency_key` conflicts (all `230` payments & `110` adjustments remain valid `Order`-linked records). Rollback: `migrate khataapp 0019`. |
| `ledger.0007_returnnote_purchase_invoice_adjust_stock` | `('ledger', '0006_financialperiod')`, `('procurement', '0014_step11b_matching_hardening')` | **1. `ReturnNote`:** make `invoice` (`commerce.Invoice`) `null=True, blank=True`; add nullable `purchase_invoice` (`FK procurement.PurchaseInvoice, null=True, blank=True, on_delete=PROTECT`); add `adjust_stock` (`BooleanField(default=True)`); add `CheckConstraint` (`invoice__isnull=False \| purchase_invoice__isnull=False`). | Currently `0` `ReturnNote` rows in `db.sqlite3`. Defaults preserve 100% of existing `commerce.Invoice` Sales/Purchase return behavior. Rollback: `migrate ledger 0006`. |

---

### **11B-6 — Backend View/Payables Enrichment & Verification Gate**
- Expose structured 3-column item comparisons, plain Hindi/Hinglish mismatch summaries, payment-hold badges (`is_payment_blocked`, `blocked_amount`, `allowed_payable`), and SoD action flags (`can_resolve`, `can_post`, `sod_blocked_reason`) cleanly in `views_grn_workflow` and `views_payables` contexts without changing global shell (`base_ui.html`) or Phase 11C/11D drawer UI.

---

## 3. Read-Only Reconciliation Plan for Historical Orphaned Vouchers (`LedgerTransaction` `805–810`) (Safeguard #9)

### Verified Read-Only Forensics (`db.sqlite3`)
All 7 `voucher_type='purchase_invoice'` vouchers in `db.sqlite3` belong to `owner_id = 320` (`tenant_step5_a`, `Party id=278 = 'Apex Industrial Supplies T1'`):

| `LedgerTransaction.id` | `date` | `reference_type` | `reference_id` | `reference_no` | GL Entries (`DR PURCHASE` / `CR PARTY_278`) | Backing Record Exists? | Classification |
|---|---|---|---|---|---:|---|---|
| **`805`** | `2026-11-26` | `procurement.PurchaseInvoice` | `2` | `INV-SUPP-MATCH-01` | `₹6,000.00` | **NO (`Missing`)** | Pre-11B Orphaned Test Run (`MATCH-2026-27-00001`) |
| **`806`** | `2026-11-26` | `procurement.PurchaseInvoice` | `5` | `INV-SUPP-MATCH-01` | `₹6,000.00` | **NO (`Missing`)** | Pre-11B Orphaned Test Run (`MATCH-2026-27-00004`) |
| **`807`** | `2026-11-26` | `procurement.PurchaseInvoice` | `10` | `INV-SUPP-MATCH-01` | `₹6,000.00` | **NO (`Missing`)** | Pre-11B Orphaned Test Run (`MATCH-2026-27-00008`) |
| **`808`** | `2026-11-26` | `procurement.PurchaseInvoice` | `14` | `INV-SUPP-MATCH-01` | `₹6,000.00` | **NO (`Missing`)** | Pre-11B Orphaned Test Run (`MATCH-2026-27-00012`) |
| **`809`** | `2026-11-26` | `procurement.PurchaseInvoice` | `18` | `INV-SUPP-MATCH-01` | `₹6,000.00` | **NO (`Missing`)** | Pre-11B Orphaned Test Run (`MATCH-2026-27-00016`) |
| **`810`** | `2026-11-26` | `procurement.PurchaseInvoice` | `22` | `INV-SUPP-MATCH-01` | `₹6,000.00` | **NO (`Missing`)** | Pre-11B Orphaned Test Run (`MATCH-2026-27-00020`) |
| **`811`** | `2026-11-27` | `procurement.PurchaseInvoice` | `26` | `INV-SUPP-MATCH-01` | `₹6,000.00` | **YES (`ThreeWayMatch id=25`)** | Valid Live Test Voucher (`MATCH-2026-27-00024`) |

### Non-Destructive Governance & Reconciliation Protocol
1. **Strict Preservation Rule (Zero Silent Mutations):** Phase 11B migrations and code will **never** delete, reverse, or rewrite `LedgerTransaction` `805..810`.
2. **Diagnostic Audit Command (Read-Only):** Add a read-only management check (`audit_procurement_gl_reconciliation`, reporting `orphaned_purchase_vouchers` where `reference_type='procurement.PurchaseInvoice'` and no `PurchaseInvoice` exists) showing exact variance (`₹36,000.00` across `805..810` for `owner=320`).
3. **Optional Owner-Authorized Remediation (Outside Phase 11B Auto-Migrations):** Only if the repository owner explicitly authorizes cleanup of `tenant_step5_a` (`owner=320`) test history, record formal offsetting `JournalVoucher` (`DR PARTY_278 ₹36,000` / `CR PURCHASE ₹36,000` with audit narration citing `TXN 805–810`), leaving immutable audit history intact rather than deleting historical rows.
