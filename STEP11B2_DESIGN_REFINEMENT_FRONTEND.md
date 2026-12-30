# STEP 11B-2 DESIGN REFINEMENT — FRONTEND PRE-POSTING JOURNAL PREVIEW & UX

**Project:** JaisTech ERP / Billentra  
**Reused Pages (No Shell Redesign):** `procurement/templates/procurement/match_detail.html`, `procurement/templates/procurement/grn_detail.html`, `procurement/templates/procurement/posting_history.html`  
**Language & Tone:** Beginner-friendly Hindi/Hinglish primary explanation + collapsible technical ledger table  

---

## 1. Pre-Posting Journal Preview Component (`match_detail.html`)

Shown only when `not match.is_posted and (match.status == 'matched' or match.is_exception_approved)` **before** clicking **"Authorize & Post Financials"**:

1. **Header Summary Card (Hinglish: *"Khata Entry Preview — Post karne se pehle check karein"*):**
   - **Supplier:** `{{ match.supplier.name }}`
   - **Bill Number:** `{{ match.supplier_invoice.invoice_number }}`
   - **GRN Reference(s):** Linked GRNs (showing *"Maal pehle hi stock mein jud chuka hai (GRN #...); ab sirf Supplier ke hisaab / khate ki entry hogi — dobara stock nahi badhega"* -> clarifies **Stock Effect = Zero** at bill posting!)
2. **Financial Summary Breakup (Plain Language):**
   - *Taxable Bill Amount (Bina Tax):* `₹{{ preview.taxable_total }}`
   - *Discount Katouti:* `- ₹{{ preview.discount_total }}`
   - *GST Input Credit Breakup:* One clean line per rate slab (`Input GST @ 5%: ₹...`, `Input GST @ 18%: ₹...`)
   - *Freight / Bhada Charges:* `+ ₹{{ preview.freight_total }}`
   - *Round-Off:* `₹{{ preview.round_off }}`
   - *Kul Payable (Supplier ko dene hain):* **`₹{{ preview.total_payable }}`**
3. **Expected GL Debit / Credit Table (Balanced Check Badge `DR == CR ✓`):**
   - Table showing exact preview lines computed read-only by shared service helper `ThreeWayMatchingService.build_gl_preview(match)` (same pure math builder called by `approve_and_post_financials` so preview **never** drifts from posted GL!).

---

## 2. Confirmation, Duplicate-Submit Prevention & Retry UX

1. **Confirmation Modal / Guarded Submit:**
   - Replace browser `window.confirm(...)` with a clean Bootstrap confirmation modal (matching `#resolveModal` pattern) summarizing `total_payable`, `supplier.name`, and explicit notice: *"Khata post hone ke baad yeh bill lock ho jayega — badlav sirf Debit Note se hoga."*
2. **Double-Click / Duplicate-Submit Prevention:**
   - Disable submit button immediately on submit (`btn.disabled = true`), switch label to spinner (*"Khata mein entry ho rahi hai..."*), and pass deterministic idempotency token / `match.id` lock check on the backend.
   - If the user hits Back or retries the POST after a network timeout, the server finds `match.is_posted == True` -> returns cleanly with an informational message (*"Yeh bill pehle hi Voucher #X se khate mein post ho chuka hai — dubara entry nahi ki gayi"*) instead of throwing an error or double-posting!
3. **Failure Visibility:**
   - If `FinancialPeriod` is closed or an invariant fails cleanly, flash clear Hinglish + technical error message at the top of `match_detail.html`, re-enable the form cleanly, and guarantee **0** partial DB writes.

---

## 3. GRN Detail (`grn_detail.html`) Stock Effect Safety UX

- Before clicking **"Accept & Post Physical Stock"**:
  - Show exact list of warehouse quantities & batches to be added (*"Accepted Maal: +X units Warehouse [Name] mein judenge; Rejected/Damaged maal stock mein nahi judega"*).
  - Add submit-button disable + loading spinner (*"Stock update ho raha hai..."*), plus page-level `{% if messages %}` rendering (if not already present on `grn_detail.html`) so errors/idempotent notices always appear visibly.
