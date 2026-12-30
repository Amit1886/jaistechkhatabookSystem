# STEP 11B-2 DESIGN REFINEMENT — ACCOUNTING CALCULATION & GL FORMULAS

**Project:** JaisTech ERP / Billentra  
**Scope:** Exact GL Posting Arithmetic inside `ThreeWayMatchingService.approve_and_post_financials` & `ledger/services/posting.py`  

---

## 1. Precision, Quantization & Currency Rules

- **All intermediate and GL amounts use `Decimal` (`ROUND_HALF_UP`).** Never use Python `float`.
- Monetary quantization: `_MONEY_Q = Decimal("0.01")`.
- Quantity quantization: `_QTY_Q = Decimal("0.001")` (`StockLedger` supports `decimal_places=2`, `ProductBatch` `decimal_places=2`).
- Every GL voucher must pass `_validate_gl_lines(lines)` AND match `LedgerTransaction` CheckConstraints:
  $$\sum \text{Debit} = \sum \text{Credit} = \text{invoice\_total} > 0$$

---

## 2. Line & Header Accounting Formulas

For each `PurchaseItem` $i$ on `PurchaseInvoice`:
1. **Gross Line Amount:** $G_i = \text{q}(qty_i \times rate_i)$
2. **Line Discount:** $D_i = \text{q}(\text{discount\_amount}_i)$ (`metadata["line_mappings"][str(i.id)]["discount_amount"]` or column `0.00`)
3. **GST-Inclusive vs Exclusive Extraction (`is_gst_inclusive`):**
   - **Exclusive (`is_gst_inclusive = False`):**
     $$\text{Taxable}_i = \max(0, G_i - D_i), \qquad \text{Tax}_i = \text{tax\_override}_i \;\text{or}\; \text{q}\!\left(\text{Taxable}_i \times \frac{\text{gst\_rate}_i}{100}\right)$$
   - **Inclusive (`is_gst_inclusive = True`, $\text{gst\_rate}_i > 0$):**
     $$\text{NetIncl}_i = \max(0, G_i - D_i), \qquad \text{Taxable}_i = \text{q}\!\left(\frac{\text{NetIncl}_i}{1 + \text{gst\_rate}_i/100}\right), \qquad \text{Tax}_i = \text{q}(\text{NetIncl}_i - \text{Taxable}_i)$$
4. **Header Discount Allocation (`header_disc`):**
   $$\text{Total\_Taxable\_Purchase} = \max\!\left(0,\; \sum_i \text{Taxable}_i - \text{header\_disc}\right)$$
   *(If `header_disc` reduces taxable base proportionally across GST slabs when GST applies, reduce each bucket pro-rata cleanly before summing `Tax_bucket[rate]`; when `step11b1_audit` exists, verify against `audit["totals"]` so preview and posted GL match identically!)*
5. **Rate-Bucketed Input GST (`INPUT_GST_<rate>`):**
   - Group line taxes by quantized slab `gst_rate_i` (e.g. `5`, `12`, `18`, `28`), skipping `rate == 0` when tax is `0.00`.
   - Resolve ledger account via **`get_or_create_gst_account(owner, "input", gst_rate)`** -> creates `INPUT_GST_5`, `INPUT_GST_12`, `INPUT_GST_18` (`LedgerAccount.AccountType.ASSET`, `is_system=True`), replacing the legacy `rate=None` generic `INPUT_GST` call at `grn_workflow_service.py:1876`.
6. **Freight & Additional Charges (`freight_charges + other_charges`):**
   - Resolve `freight_actual = q(inv_meta.freight_charges + inv_meta.other_charges)`.
   - When `freight_actual > 0`: post to dedicated system/expense ledger `FREIGHT_INWARD` (`LedgerAccount(code="FREIGHT_INWARD", name="Freight Inward", account_type=EXPENSE, is_system=True)`, extending `SYSTEM_ACCOUNTS` cleanly or creating expense ledger safely).
7. **Header Round-Off (`ROUND_OFF`):**
   $$\text{Computed\_Total} = \text{Total\_Taxable\_Purchase} + \sum_r \text{GST\_Bucket}[r] + \text{freight\_actual}$$
   $$\text{Round\_Off} = \text{q}(\text{invoice\_total} - \text{Computed\_Total})$$
   - Validate $|\text{Round\_Off}| \le \text{policy.header\_round\_off\_max}$ (unless managerial exception approved on `ThreeWayMatch`).
   - If $\text{Round\_Off} > 0$: `DR ROUND_OFF` (`Expense/Indirect Adjustment`).
   - If $\text{Round\_Off} < 0$: `CR ROUND_OFF` (`Income/Rounding Gain`, credit `abs(Round_Off)`).
8. **Total Payable (`PARTY_<supplier.id>`):**
   - Always `CR PARTY_<supplier.id> = q(invoice_total)` (`party_id = supplier.id`).

---

## 3. Worked Numerical Examples (Exact Debit/Credit Verification)

### Example A — Multi-Rate Exclusive GST + Freight + Round-Off
- Item 1: Sugar, `qty=2 bag`, `rate=₹2,000`, `5% GST` -> Taxable `₹4,000.00`, `INPUT_GST_5 = ₹200.00`
- Item 2: Oil, `qty=5 pcs`, `rate=₹500`, `12% GST` -> Taxable `₹2,500.00`, `INPUT_GST_12 = ₹300.00`
- Freight: `₹150.00`; Supplier Bill Total rounded to `₹7,150.40` -> `Round_Off = +₹0.40`
- **Posted GL Lines (`DR == CR == ₹7,150.40`):**
  - `DR PURCHASE`: `₹6,500.00`
  - `DR INPUT_GST_5` (`Input GST @ 5%`): `₹200.00`
  - `DR INPUT_GST_12` (`Input GST @ 12%`): `₹300.00`
  - `DR FREIGHT_INWARD`: `₹150.00`
  - `DR ROUND_OFF`: `₹0.40`
  - `CR PARTY_<id>`: `₹7,150.40`

### Example B — GST-Inclusive Pricing + Negative Round-Off
- Item: `5 pcs` @ `₹118.00` inclusive (`18% GST`), `invoice_total = ₹589.80` (`NetIncl = ₹590.00`)
- Taxable: `590.00 / 1.18 = ₹500.00`; `INPUT_GST_18 = ₹90.00`; `Computed = ₹590.00`; `Round_Off = -₹0.20`
- **Posted GL Lines (`DR == CR == ₹590.00`):**
  - `DR PURCHASE`: `₹500.00`
  - `DR INPUT_GST_18`: `₹90.00`
  - `CR ROUND_OFF`: `₹0.20`
  - `CR PARTY_<id>`: `₹589.80`
- **Verification:** `Total DR (500 + 90 = ₹590.00) == Total CR (0.20 + 589.80 = ₹590.00)`. Exact match!

---

## 4. `PurchaseInvoice.status` Canonical Choice Handling

- **Current Model Choices (`procurement/models.py:653-657`):** `draft`, `duplicate`, `posted`, `failed` (missing `"approved"`!).
- **Bug Today (`grn_workflow_service.py:1930`):** Writes `invoice.status = "approved"`, contradicting `PurchaseInvoice.Status`!
- **Design Fix (Phase 11B-2 vs 11B-5):**
  - **Without new migration (`11B-2`):** Write `invoice.status = PurchaseInvoice.Status.POSTED` (`"posted"`) when `approve_and_post_financials()` succeeds (and treat `status in ("posted", "approved")` identically during reads/guards for backward compatibility with live DB row `id=26`).
  - **In `11B-5` Schema Migration:** Optionally add `approved` / `submitted` / `mismatch_hold` / `cancelled` cleanly alongside `is_posted` and `is_locked` booleans.
