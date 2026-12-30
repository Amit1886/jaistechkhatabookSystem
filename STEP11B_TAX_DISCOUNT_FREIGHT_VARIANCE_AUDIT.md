# STEP 11B — TAX, DISCOUNT, FREIGHT & ROUNDING VARIANCE AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Stage:** Phase 11B — Stage 1 Audit  
**Primary Sources:** `procurement/models.py`, `procurement/grn_workflow_service.py`, `commerce/models.py`, `ledger/services/posting.py`, `khataapp/models.py`

---

## 1. Tax / GST Variance Audit

### 1.1 Verified Defects in Current Implementation
1. **Zero Tax Verification in Matching (`procurement/grn_workflow_service.py:615-698`):**
   - `ThreeWayMatchingService.perform_match` never inspects `inv_item.gst_rate`, `po_item.tax_percent`, `po.tax_percent`, `po.tax_amount`, or `PurchaseInvoice` tax totals.
   - `ThreeWayMatch.tax_variance` (`models.py:1412`) is never updated during matching — confirmed **`0.00`** on all 5 DB rows including `PurchaseInvoice id=29` (`INV-SUPP-TAX-ERR`, ₹6,000 + 18% GST ₹1,080 = ₹7,080 against 0%-tax PO `481`).
2. **Broken Tax Arithmetic & Single-Bucket Posting in GL (`grn_workflow_service.py:781-790`):**
   ```python
   tax_amount = Decimal("0.00")
   for itm in invoice.items.all():
       if itm.gst_rate and itm.gst_rate > 0:
           tax_amount += (itm.rate * itm.qty) * (itm.gst_rate / Decimal("100.00"))
   gst_ac = get_or_create_gst_account(owner, "input", None) if tax_amount > 0 else None
   taxable_amount = total_amount - tax_amount
   ```
   - **Defect A (Unquantized Decimals):** `tax_amount` is not quantized to `0.01`, risking paise mismatch vs supplier tax invoice and `LedgerEntry` rounding drift.
   - **Defect B (Assumes Exclusive Rate Even When `rate` Is GST-Inclusive):** `(itm.rate * itm.qty) * (gst_rate / 100)` overstates GST if the user/OCR captured a GST-inclusive unit rate (`₹118 @ 18% -> ₹18` GST instead of `118 * 0.18 = ₹21.24`).
   - **Defect C (`taxable_amount = total_amount - tax_amount` Residual Masking):** Subtracting computed tax from `invoice_total` dumps freight, discounts, and rounding errors straight into the `PURCHASE` expense ledger instead of dedicated variance/freight/round-off handling!
   - **Defect D (`rate=None` Lumps All Rates Into `INPUT_GST`):** `get_or_create_gst_account(owner, "input", rate)` (`ledger/services/posting.py:79`) already supports rate-specific ledgers (`INPUT_GST_5`, `INPUT_GST_18`), yet `grn_workflow_service.py:786` explicitly passes `None`, losing 5%/12%/18%/28% ITC bucket traceability!
   - **Defect E (No CGST/SGST vs IGST Breakdown):** Neither `PurchaseInvoice` nor `PurchaseItem` stores `cgst_amount`, `sgst_amount`, `igst_amount`, `hsn_code`, or place-of-supply check (`supplier.state` / `supplier.gst[:2]` vs owner's `CompanySettings` / state), preventing intra-state vs inter-state validation.

---

## 2. Discount Audit

| Level | `commerce.Order` Support | `procurement.PurchaseInvoice` / `ThreeWayMatch` Support | Verified Risk |
|---|---|---|---|
| **Item-level discount** | `OrderItem` has **NO** discount column (`commerce/models.py:375-400`) | `PurchaseItem` has **NO** `discount_percent` or `discount_amount` column (`models.py:713-739`) | Supplier item discounts alter effective unit rate/taxable base, causing false `PRICE` mismatches or ignored missing discounts. |
| **Invoice-level discount** | `Order` supports `discount_type` (`none, percent, flat`), `discount_value`, `discount_amount`, `festival_discount_amount` (`commerce/models.py:228-249`, pre-tax in `compute_totals` `line 352`) | **Completely absent** on `PurchaseInvoice` and ignored in `grn_workflow_service.py` | If a PO had a 10% header discount (`po.discount_amount > 0`), `grn_landed` uses gross `grn_item.unit_cost` without header discount allocation, producing false `net_variance`! |
| **Sequential / Discount->Tax order** | `Order.compute_totals`: `(subtotal - discount_amount) * tax_percent / 100` | Absent | Step 11 must enforce GST on **post-discount** taxable value (`taxable = gross - discount`, then GST). |

---

## 3. Freight, Sundry & Additional Charges Audit

| Aspect | Current State | Verified Gap |
|---|---|---|
| **Data Storage** | `Order.bill_sundry` JSONField exists (`commerce/models.py:193`), included post-tax in `Order.total_amount()` (`line 305`). `PurchaseInvoice` has **NO** freight/packing/insurance/other charges fields. | Extra freight on a supplier bill must either be padded into `invoice_total` (corrupting `PURCHASE` taxable calculation) or omitted. |
| **Matching** | `MatchDiscrepancy.DiscrepancyType.FREIGHT` exists (`models.py:1469`), **never constructed anywhere in code**. | Unexpected freight / packing / loading charges billed by supplier without PO agreement are **never detected or flagged**. |
| **Tax & Landed Cost** | No handling for GST-taxable vs non-taxable freight, and no allocation to item landed cost (`ProductBatch.unit_cost`). | Note: If freight is already posted in GRN (`Stock` / `ProductBatch` was created at Step 10 accept), changing historical `ProductBatch.unit_cost` retro-actively must NOT mutate accepted inventory quantities; freight variance on the bill should post separately (e.g., `FREIGHT_INWARD` / `PURCHASE` expense + Input GST if taxable, or require exception approval). |

---

## 4. Rounding & Tolerance Design Rules Required for Phase 11B

1. **Authoritative Header Formula (Every `PurchaseInvoice`):**
   `Net Total = Subtotal (sum of line qty * base_rate) - Discounts + Taxable/Chargeable Freight & Other Charges + Total GST (CGST+SGST or IGST) + Round-Off`
   Enforce `abs(header_net - ledger_debit_total) == Decimal("0.00")`.
2. **Configurable Variance & Rounding Tolerances:**
   - **Tax Variance Tolerance:** `<= ₹1.00` (GST invoice rounding difference) -> auto-absorb into Round-Off / flag info; `> ₹1.00` or **any GST rate mismatch (`inv_gst_rate != expected_gst_rate`)** -> `MatchDiscrepancy(TAX_RATE)` + `tax_mismatch` hold!
   - **Round-Off Tolerance:** `abs(round_off) <= Decimal("1.00")` allowed cleanly; `abs(round_off) > Decimal("1.00")` triggers mismatch hold.
   - **Freight / Extra Charge Check:** Compare billed `freight_charges` + `other_charges` against expected `Order.bill_sundry_total()`; any unapproved excess `> ₹0` creates `MatchDiscrepancy(FREIGHT)` and holds payment/posting until manager resolution.
