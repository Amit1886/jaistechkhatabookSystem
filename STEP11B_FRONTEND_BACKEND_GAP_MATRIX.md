# STEP 11B — FRONTEND & BACKEND GAP MATRIX (WITH NON-TECHNICAL SHOPKEEPER UX AUDIT)

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Stage:** Phase 11B — Stage 1 Audit  
**Scope Note:** Audits Backend & Frontend separately. Zero UI code changes executed; Global Popover / Left History Drawer / Center Modal rollout belongs to **Phase 11C/11D**.

---

## 1. Backend vs. Frontend Responsibility & Gap Separation

| Gap ID | Layer | Inspected File(s) & Observed State | Non-Technical User Impact | Required Phase |
|---|---|---|---|---|
| **G-BE-01** | Backend (`grn_workflow_service.py`) | `perform_match` checks only single-GRN `inv_qty > accepted` & `>2%` price diff; ignores GST, discounts, freight, round-off, cumulative invoiced qty, missing/unordered items, unit conversions, `supplier` mismatch, `product=None`. | Wrong-GST bills (`INV-SUPP-TAX-ERR`) mark `matched`; multiple bills can double-bill 1 GRN. | **Phase 11B (`11B-1`)** |
| **G-BE-02** | Backend (`automation_engine.py`, `ledger/signals.py`, `posting.py`) | `approve_purchase_draft` creates both `commerce.Invoice` (triggering `gl_post_invoice` GL + Stock `IN`) AND `PurchaseInvoice`; deleting/recreating `PurchaseInvoice` orphaned `₹36,000` (`id=805..810`). | Double AP/GST/Stock risk; orphaned GL vouchers; `invoice.status="approved"` invalid enum. | **Phase 11B (`11B-2`)** |
| **G-BE-03** | Backend (`advanced_supplier_payment_service.py`, `ledger/services/posting.py`) | `SupplierPayment` & `SupplierAdvanceAdjustment` never check `ThreeWayMatch` holds (`₹2.5L` paid without match); `ReturnNote` cannot link `PurchaseInvoice` or support financial-only (`adjust_stock=False`) Debit Notes; `views_payables.py` & `advanced_supplier_payment_service.py` contain duplicate methods. | Disputed/mismatched bills can be paid; GST/rate-difference Debit Notes corrupt stock. | **Phase 11B (`11B-3`)** |
| **G-BE-04** | Backend (`views_grn_workflow.py`, `automation_api_views.py`, `views_payables.py`, `ledger/views.py`) | Matching/resolve/post/GRN views check `@login_required` only (zero APGS/ABAC/SoD/`@require_POST`); `PurchaseCaptureOCR/Json/Voice` & `views_payables` & `ledger/views` still use `owner=request.user`; `resolve_exception` allows self-approval. | Cross-subuser breakage; clerk can create bill, resolve own variance, and post GL voucher. | **Phase 11B (`11B-4`)** |
| **G-BE-05** | Backend (`procurement/views_grn_workflow.py` + `STEP11` Bill Views/APIs) | No `PurchaseInvoice` create/list/detail endpoint or view; `match_detail` context lacks structured 3-column item comparisons, variance Hindi explanations, blocked-payment summary, or payment eligibility summary. | Backend supplies only raw `MatchDiscrepancy` text and raw IDs (`PO #481`, `Voucher #811`). | **Phase 11B (`11B-6`)** / **11C** |
| **G-FE-01** | Frontend (`procurement/urls.py`, `three_way_match_dashboard.html`) | Zero UI screens for `PurchaseInvoice` entry/list/detail (`bills/`, `bills/new/`, `bills/<id>/`); Match Dashboard uses manual unlinked dropdowns (GRN + Bill) allowing cross-supplier selection. | Shopkeeper cannot enter *"Supplier ka bill aaya"* in UI without API/Admin. | **Phase 11C** *(Backend data prep in 11B)* |
| **G-FE-02** | Frontend (`core/templatetags/enterprise_navigation.py`, `accounts/templates/accounts/dashboard.html`) | Sidebar `"Suppliers & Vendors"` omits Matching & Exceptions; Dashboard hub flow stops at `"8. Stock Posted"`. | Matching & holds hidden from shopkeeper daily workflow. | **Phase 11D** |
| **G-FE-03** | Frontend (`three_way_match_dashboard.html`, `match_detail.html`, `exception_queue.html`, `posting_history.html`) | Accounting jargon (*"Physical Landed Value"*, *"Three-Way Reconciliation"*), raw PKs (`PO #481`, `Voucher #...`), native JS `confirm()`, no Hindi/Hinglish explanations (*"Supplier ka bill"*, *"Dukaan par kitna maal aaya"*, *"Rate mein antar"*, *"Itna payment abhi rokna hai"*), no mobile `<768px` stacked cards, no SoD button guard, raw Python exception banners (`str(ex)`). | Beginner shopkeeper cannot understand what is wrong, what happens on Approve/Reject, or how much payment is blocked. | **Phase 11C** |
| **G-FE-04** | Frontend (`portal/views.py:303,388`) | Supplier Portal queries `commerce.Invoice` instead of supplier's `procurement.PurchaseInvoice` + `ThreeWayMatch` hold reason. | Suppliers cannot view bill hold status on portal. | **Phase 11D** |

---

## 2. Plain Hindi/Hinglish Shopkeeper UX Translation Contract (For Stage 2 Data Payloads & Phase 11C Templates)

Matching service outputs (`MatchDiscrepancy.notes` / view summaries) generated in Phase 11B should populate plain explanations paired with technical data reserved for secondary **Advanced Details**:

| Technical Condition | Plain Shopkeeper Summary (Hindi/Hinglish) | Action & Impact Banner | Advanced Details |
|---|---|---|---|
| `MATCHED` (0 variance) | *"Supplier ka bill, Order aur Dukaan par aaye maal se poori tarah mil gaya hai."* | *"Confirm & Khata Entry karein — payment unlock ho jayega."* | `PO # -> GRN -> PurchaseInvoice`, Taxable/GST breakdown |
| `QUANTITY_MISMATCH` | *"Dukaan par kitna maal aaya ({{ accepted }}) aur Bill mein kitna maal likha hai ({{ billed }}) — {{ diff }} unit ka fark hai."* | *"Itna payment abhi rokna hai (₹{{ blocked_amt }}). Manager jaanch ke baad manzoor karein ya Debit Note banayein."* | `po_item_id`, `grn_item_id`, `rejected/damaged/short` counts |
| `PRICE_MISMATCH` | *"Rate mein antar: Order ke hisaab se ₹{{ po_rate }} tha, bill mein ₹{{ inv_rate }} lagaya gaya hai."* | *"Approval ke bina bill khata mein nahi jayega; payment hold par hai."* | `%` variance vs tolerance threshold |
| `TAX_MISMATCH` | *"Tax mein antar: Order par {{ expected_gst }}% GST tha, supplier ke bill mein {{ actual_gst }}% (₹{{ tax_diff }} zyada) lagaya hai."* | *"GST sahi karwayein ya manager approval ke baad hi manzoor karein."* | HSN, rate bucket (`INPUT_GST_18`), CGST/SGST vs IGST |
| `DUPLICATE_INVOICE` | *"Ye bill number ({{ invoice_number }}) pehle se darj hai — dobara entry aur double payment roka gaya."* | *"Purana bill dekhein; naya bill cancel karein."* | Normalized key + existing `PurchaseInvoice.id` |
| Missing/Unordered Item | *"Bill mein aisa item likha hai jo Order/GRN mein nahi tha"* / *"Order ka item bill mein chhoot gaya."* | *"Item verify karein ya revise bill mangwayein."* | Line IDs & SKU trace |
| Freight / Discount Variance | *"Bill mein alag bhada/charge (₹{{ freight_diff }}) ya discount ka antar hai."* | *"Manager approval ke bina approve na karein."* | `bill_sundry`, `discount_amount`, `round_off` |
