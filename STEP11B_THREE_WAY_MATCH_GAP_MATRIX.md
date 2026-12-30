# STEP 11B — THREE-WAY MATCHING GAP MATRIX

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Stage:** Phase 11B — Stage 1 Audit  
**Primary Sources:** `procurement/grn_workflow_service.py:529-843`, `procurement/models.py:644-739,1127-1496`, `procurement/automation_engine.py:227-309,544-660`

---

## 1. Comprehensive Requirement Check Matrix (PO -> GRN -> PurchaseInvoice)

### 1.1 Quantity Dimensions

| Dimension | Current Behavior & Exact Code Location | Verified Gap / Failure Mode | Severity |
|---|---|---|---|
| **Ordered qty** | Stored on `OrderItem.qty` (`PositiveIntegerField`) and copied to `GoodsReceiptItem.ordered_quantity` (`DecimalField`) | `OrderItem.qty` is integer-only (`automation_engine.py:573` rounds fractional qty via `_qty_decimal_to_int`), while `PurchaseItem.qty` & `GoodsReceiptItem` support decimals (`0.001`/`0.00`). | Medium |
| **Received qty** | Validated against remaining PO qty on `create_grn` (`grn_workflow_service.py:235-252`) excluding `REJECTED` GRNs | Works for GRN creation; matching service never references `received_quantity` vs billed qty. | Low |
| **Accepted qty** | Checked only via `inv_item.qty > matching_grn_item.accepted_quantity` (`line 647`) for a single GRN | Does **not** subtract quantities already billed on other active `PurchaseInvoice`s for the same GRN/PO (**multi-bill overbilling vulnerability** proved in DB on PO `481`/GRN `42`: `6+10+6+6=28` billed vs `6` accepted!). | **CRITICAL** |
| **Rejected / Damaged / Short / Hold qty** | Tracked on `GoodsReceiptItem` (`record_inspection`, `lines 344-357`: sum must equal `received_quantity`) | If supplier bills for rejected/damaged/hold qty (`inv_qty = received_qty > accepted_qty`), generic message says *"Over-invoiced!"* without explaining how many units were `rejected`/`damaged`/`hold`. | High |
| **Pending delivery / Partial receipts** | `accept_grn` computes PO `partial` vs `fulfilled` across `received_quantity` (`lines 511-523`) — **bug:** even rejected qty marks PO `fulfilled`! | Line `515` sums `received_quantity` instead of `accepted_quantity`! And matching shows no pending-GRN / unbilled-GRN qty breakdown. | High |
| **Over-receipt** | `create_grn` (`line 248`) hard-blocks `rcv_qty > outstanding_qty` with `ValidationError` | No configurable over-receipt tolerance on GRN; match status enum `OVER_RECEIVED` (`models.py:1365`) is unused dead code. | Medium |
| **Multiple GRNs -> 1 PO / Bill** | `ThreeWayMatch.goods_receipt_note` (`models.py:1384`) is a single non-null FK | **Unsupported.** Consolidated bill covering Truck 1 (`GRN-1`) + Truck 2 (`GRN-2`) cannot match both GRNs cleanly. | **CRITICAL** |
| **Multiple Invoices -> 1 PO / GRN** | `ThreeWayMatch.objects.filter(owner=owner, supplier_invoice=invoice)` (`line 574`) allows N invoices per GRN | **Unsafe.** Each subsequent partial invoice compares against the full `grn_item.accepted_quantity` independently with zero cumulative `previously_invoiced_qty` deduction. | **CRITICAL** |
| **Multiple POs -> 1 Invoice** | Single `ThreeWayMatch.purchase_order` FK & `PurchaseInvoice.order` FK | Not supported directly unless split or M2M PO/GRN matching is added; should remain explicitly scoped (recommended: 1 PO -> N GRNs -> N Invoices cleanly first, with optional multi-PO consolidated invoice mapping via `PurchaseItem.po_item` if approved). | Medium |
| **Returns & Debit Notes** | `ledger.ReturnNote` links only to `commerce.Invoice` (`ledger/models.py:501`) | Match engine never nets Debit Notes / purchase returns when verifying remaining billable / payable amounts. | High |
| **Unit conversions** | `ProductUnit` (`models.py:414`) used ONLY in `automation_engine.normalize_units_for_draft` (`line 227`) | `ThreeWayMatchingService.perform_match` **ignores `inv_item.unit` completely** — `1 Box` vs `10 Pcs` compares `1 <= 10` numerically as a false match or false mismatch! | High |

### 1.2 Rate & Precision Dimensions

| Dimension | Current Behavior & Code Location | Verified Gap | Severity |
|---|---|---|---|
| **PO rate vs GRN rate vs Invoice rate** | `perform_match` compares `inv_item.rate` against `matching_grn_item.unit_cost` (`line 662`) with `PRICE_TOLERANCE_PERCENT = Decimal("0.02")` (`2%`) | Hardcoded class constant `2%`; no distinction between overcharge (`> +2%`) vs savings (`< -2%`); never populates `match.price_variance` (`DB shows 0` even when variance is ₹200/unit on Match `27`!). | High |
| **Rounding & currency precision** | `PurchaseItem.rate`, `invoice_total`, `ThreeWayMatch` fields are `Decimal(14,2)`; `qty` is `Decimal(14,3)` | GL tax loop (`line 784`) multiplies unquantized `itm.rate * itm.qty * gst_rate / 100` without `.quantize(Decimal("0.01"))`. No +/- ₹1.00 round-off check or header rounding rule. | High |

### 1.3 Invoice Variance Detection Matrix

| Variance Scenario | Detected Currently? | Evidence / Gap |
|---|---|---|
| **Overbilling (header total > accepted + tax)** | **PARTIAL** | Only caught if item `qty > accepted` or `rate_diff > 2%`. Missed completely on tax inflation (`INV-SUPP-TAX-ERR`, Match `28` `MATCHED` with `net_variance=₹1080`!), freight padding, or multi-invoice split billing. |
| **Underbilling (`inv_total < expected`)** | **NO** | Never flagged unless `rate` dropped `> 2%`. Short quantity (`inv_item.qty < accepted_quantity`, e.g., partial billing) silently marks `status="matched"`! |
| **Wrong rates** | **YES (>2%)** | Works per item (`PRICE` discrepancy), though `match.price_variance` column stays `0.00` and line-level SKU matching uses `.first()`. |
| **Wrong quantities / Rejected billed** | **PARTIAL** | Flagged for single-bill excess over `accepted_quantity`; breaks on cumulative multi-bills, missing PO lines, or `product=None` (`AttributeError`). |
| **Duplicate invoices** | **NO (in Match Service)** | `ThreeWayMatch.MatchStatus.DUPLICATE_INVOICE` exists in `models.py:1363` as dead enum; `perform_match` never checks `(owner, supplier, normalized_invoice_number)`! `automation_engine.py:286` checks `Order.invoice_number__iexact` only (whitespace/slash variants like `INV-01` vs `INV/01` bypass it) and ignores `PurchaseInvoice`! |
| **Tax mismatch** | **NO** | Confirmed DB bug: `PurchaseInvoice id=29` (`18% GST`, `₹7,080`) vs PO `481` (`0% GST`, `₹6,000` accepted) passed as **`matched`**. |
| **Discount / Unexpected Freight charges** | **NO** | Never checked by `perform_match`; `PurchaseInvoice` lacks both fields. |
| **Missing PO/GRN items (`accepted > 0`, omitted on bill)** | **NO** | Loop only iterates `invoice.items.all()`, ignoring unbilled GRN/PO lines (`under-billing` vs `partial_invoice`). |
| **Unordered items (`inv_item` not on PO/GRN)** | **PARTIAL / CRASHES** | Caught when `inv_item.product` is set; **crashes with `AttributeError` (`line 641`) when `inv_item.product` is `None` (`raw_name`-only OCR item)!** |
| **Supplier / PO mismatch / FY date guard** | **PARTIAL** | `grn.purchase_order_id == po.id` verified (`line 561`), **but `invoice.supplier_id != po.party_id` is NOT checked in `perform_match` (`line 567`)!!** (`invoice.order_id` mismatch also unchecked if invoice already linked to another PO!). Financial period check runs only at `sync_gl_transaction` posting time. |
