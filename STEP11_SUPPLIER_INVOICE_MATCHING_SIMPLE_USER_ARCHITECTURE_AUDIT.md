# BILLENTRA — STEP 11 ARCHITECTURE AUDIT (MASTER REPORT)
## SIMPLE USER EXPERIENCE + COMPLETE BUSINESS TRACEABILITY

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**HEAD Commit:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Roadmap Scope:** Step 11 — Supplier Invoice & Matching (Audit & Design Only)  
**Roadmap Preservation:** Steps 1–10 Accepted & Preserved | Steps 12–16 Locked  
**Audit Mode:** STRICT READ-ONLY (Zero code, template, DB, migration, or Git state modifications)

---

## 1. Executive Summary (Plain Business + Engineering Verdict)

Billentra already possesses a **strong partial Step 11 foundation**: `procurement.PurchaseInvoice`, `PurchaseItem`, `InvoiceSource` (multi-channel OCR/WhatsApp/PDF/API capture), `PurchaseDraft`, `ThreeWayMatch`, `MatchDiscrepancy`, `ThreeWayMatchingService`, and a mature financial engine (`ledger.services.posting`, `khataapp.SupplierPayment`, `ReturnNote`).

However, this read-only architecture audit proves **three structural blockers** that make Step 11 **unusable for non-technical shopkeepers** and **unsafe for accounting/security** as currently wired:

1. **Missing User Entry & Discovery (Broken End-to-End Flow):** There are **zero UI screens or routes** in `procurement/urls.py` to upload, enter, list, or view a `PurchaseInvoice`. Even the existing `three_way_match_dashboard` and `exception_queue` are **omitted from the left sidebar** (`core/templatetags/enterprise_navigation.py:56-75`), and the Master Dashboard Hub (`accounts/templates/accounts/dashboard.html:1256-1305`) ends at **Step 8 ("Stock Posted")**.
2. **Verified Accounting, Matching & Data Integrity Defects:**
   - **Confirmed Tax Blindness in DB:** `PurchaseInvoice id=29` (`INV-SUPP-TAX-ERR`, `gst_rate=18`, `amount=7080.00` vs PO `6000.00`) currently sits in `db.sqlite3` under `ThreeWayMatch id=28` (`MATCH-2026-27-00027`) with **`status='matched'`** and **`0` discrepancies** because `ThreeWayMatchingService.perform_match` ignores GST/tax, freight, discount, under-billing, unordered items, and multi-GRN matching.
   - **Double GL Posting Hazard:** Saving a `commerce.Invoice` triggers `ledger/signals.py:gl_post_invoice -> post_invoice` (`reference_type="commerce.Invoice"`), while `ThreeWayMatchingService.approve_and_post_financials` creates a **second** `LedgerTransaction(PURCHASE_INVOICE)` referencing `"procurement.PurchaseInvoice"`. `automation_engine.approve_purchase_draft` currently creates both!
   - **Disconnected Payables & Invalid Status:** `SupplierPayment` and `AdvancedSupplierPaymentService` settle `commerce.Order.due_amount` without checking whether a `PurchaseInvoice` is matched/on hold (`mismatch_hold`). `grn_workflow_service.py:840` sets `invoice.status = "approved"`, which is not in `PurchaseInvoice.Status.choices`.
3. **Critical Security & Usability Gaps:**
   - `procurement/automation_api_views.py:77` (`PurchaseDraftRetrieveAPI`) still uses invalid `permissions.PermissionDenied` (guaranteeing **HTTP 500** on cross-tenant requests — the exact GAP-2 defect already fixed elsewhere).
   - `procurement/views_grn_workflow.py:390-540` guards matching and GL posting only with `@login_required` (missing RBAC, APGS, ABAC, and creator-vs-approver Segregation of Duties).
   - Existing matching templates expose raw database PKs (`PO #481`, `Voucher #id`), raw Python exception text (`str(ex)`), JS `confirm(...)` popups, and technical accounting jargon with **0% Hindi/Hinglish clarity**.

---

## 2. Deliverable Suite Index (9 Reports in Repository Root)

| # | Deliverable File | Focus Area |
|---|---|---|
| 1 | `STEP11_SUPPLIER_INVOICE_MATCHING_SIMPLE_USER_ARCHITECTURE_AUDIT.md` | Master Executive Audit & Final Sign-Off Decision *(This Document)* |
| 2 | `STEP11_EXISTING_ARCHITECTURE_MAP.md` | Authoritative Reuse-First Inventory of Models, Services, APIs, Signals & DB Reality |
| 3 | `STEP11_SIMPLE_USER_END_TO_END_FLOW.md` | 7-Stage Plain Hindi/Hinglish Journey, 13 User Questions & Traceability Bar |
| 4 | `STEP11_FRONTEND_UX_GAP_MATRIX.md` | 14 Verified UI, Navigation, Dashboard, Mobile, Portal & Language Gaps (`FE-01`–`FE-14`) |
| 5 | `STEP11_BACKEND_ACCOUNTING_GAP_MATRIX.md` | 13 Verified Service, Matching, Tax, Double-GL, Debt/Return & Lock Gaps (`BE-01`–`BE-13`) |
| 6 | `STEP11_EXCEPTION_HANDLING_DESIGN.md` | Complete 25-Scenario Business Exception Playbook (Hindi Copy, SoD, Stock & GL Rules) |
| 7 | `STEP11_TENANT_SECURITY_AND_DATA_TRACEABILITY_AUDIT.md` | Business-to-Payment Lineage + RBAC/APGS/ABAC/SoD/IDOR/Portal Hardening (`SEC-01`–`SEC-08`) |
| 8 | `STEP11_FRONTEND_BACKEND_TEST_PLAN.md` | All 19 Backend, Ledger, Inventory, Security, Portal & Playwright E2E Test Categories |
| 9 | `STEP11_IMPLEMENTATION_PHASE_PLAN.md` | Safe 5-Phase Implementation Sequence (`11A`–`11E`) Preserving Steps 1–10 |

---

## 3. Repository State & Read-Only Safety Confirmation

- **Git Branch:** `phase2-design-production`
- **HEAD Commit:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`
- **Database State:** Read-only read counts confirmed (`purchase_invoices=5`, `purchase_items=5`, `purchase_drafts=0`, `invoice_sources=0`, `procurement_three_way_matches=5`, `procurement_match_discrepancies=3`, `procurement_goods_receipt_notes=23`, `procurement_product_batches=34`, `khataapp_supplierpayment=230`); zero mutations performed.
- **Safety Guarantees Observed:** Zero edits to `.py`, `.html`, `.js`, migrations, settings, or `db.sqlite3`; zero Git state mutations (`commit`, `stash`, `reset`, `checkout`, `stage`). Steps 1–10 remain untouched; Steps 12–16 remain locked.

---

## 4. Simple Summary for Non-Technical Business Owners (Dukaandar / Malik Ke Liye)

Abhi Billentra mein aap **Maal mangwa sakte hain (Order - Step 9)** aur **Godown mein aaya maal check karke stock mein chadha sakte hain (GRN - Step 10)**. Lekin Step 11 (**Supplier ka Bill aur Hisaab Milana**) mein kuch zaroori hisse abhi adhoore hain:

1. **Bill Dalne ki Screen Nahi Hai:** Abhi computer par seedhe supplier ka bill photo/PDF upload karne ya PO/GRN se 1-click bill banane ki aasan screen nahi bani hai.
2. **Hisaab Check Karne Wale Button Chhupe Hue Hain:** Left menu aur mukhya dashboard par *"Supplier Bills"* aur *"Hisaab Milao"* ka option nahi dikhta, aur jo pages bane hain woh mushkil English accounting words (*"Three-Way Reconciliation"*, *"Physical Landed Value"*, `PO #481`) dikhate hain.
3. **GST aur Fark Pakadne Mein Chook:** Abhi system ne ek 18% GST wale galat bill (`INV-SUPP-TAX-ERR`, ₹7,080 vs ₹6,000) ko bhi **"Sab Sahi Hai (Matched)"** dikha diya, kyunki woh sirf quantity aur rate dekhta hai — GST%, transport bhada, discount, ya kam billing check nahi karta.
4. **Hisaab Double Chadhne aur Payment Galti ka Khatra:** Agar bill automation se aaye aur phir match se confirm ho, toh supplier ke khate mein entry **do baar** chadh sakti hai; aur abhi dispute/fark wale bill par bhi payment button roka nahi jata.

**Naya Simple Plan (Approve Hone Par):**
User ko bas **7 aasan kadam** dikhenge — *1. Maal Mangaya -> 2. Maal Aaya -> 3. Supplier ka Bill Aaya -> 4. Hisaab Milao (Hari/Peeli/Laal Jhandi) -> 5. Fark Samjhao -> 6. Khata Confirm Karo -> 7. Payment Karo* — bilkul saaf Hindi/Hinglish bhasha mein, side-by-side bill photo aur ek-click next button ke saath.

---

## 5. Master Architecture Blueprint (Reuse-First Decisions)

| Domain Need | Decision: Reuse vs Extend | Exact Existing Asset(s) |
|---|---|---|
| **Supplier Identity** | **Reuse 100%** | `khataapp.Party` (`party_type="supplier"`) + `SupplierProduct` + `SupplierProductAlias` |
| **Purchase Order** | **Reuse 100%** | `commerce.Order` (`order_type="PURCHASE"`) + `OrderItem` + `PurchaseOrderService` |
| **Goods Receipt & Stock** | **Reuse 100%** | `procurement.GoodsReceiptNote` + `GoodsReceiptItem` + `ProductBatch` + `GoodsReceiptWorkflowService` |
| **Supplier Bill & OCR** | **Extend Existing** | `procurement.PurchaseInvoice` + `PurchaseItem` + `InvoiceSource` + `PurchaseDraft` (add charges, tax fields, `attachment`, audit user fields, unique `(owner, supplier, normalized_no)` constraint, and M2M PO/GRN linkage) |
| **Matching & Exceptions** | **Harden Existing** | `procurement.ThreeWayMatch` + `MatchDiscrepancy` + `ThreeWayMatchingService` (fix tax/freight/discount/under-billing/multi-GRN/cumulative-invoicing, add atomic `select_for_update()` + SoD) |
| **Financial GL & Periods** | **Reuse + Unify Guard** | `ledger.services.posting.sync_gl_transaction` + `FinancialPeriod` + rate-wise `get_or_create_gst_account` (enforce single GL source per bill; eliminate `commerce.Invoice` signal collision) |
| **Debit Notes / Returns** | **Extend Existing** | `ledger.ReturnNote(NoteType.DEBIT)` + `post_return_note` (add nullable `purchase_invoice` FK + `adjust_stock` flag so financial-only Debit Notes do not corrupt warehouse stock) |
| **Payments & Advances** | **Extend Existing** | `khataapp.SupplierPayment` + `SupplierAdvanceAdjustment` + `AdvancedSupplierPaymentService` (add `purchase_invoice` FK + hold-block guard) |
| **Security Framework** | **Reuse Existing** | `_get_owner(request)` + `saas.utils.apgs` + `enterprise_control.abac_service` + SoD pattern from `PurchaseOrderService` |

---

## 6. Verification Checklist: The 13 User Questions & Dashboard Integration

### A. 13 User Questions Coverage
Every detail and match screen embeds `_procurement_trace_chain.html` + structured plain summary answering:
1. Item name/SKU -> `PurchaseItem.product` | 2. Supplier -> `Party.name` | 3. Business Owner -> `owner` badge | 4. Godown & Batch -> `GRN.warehouse` + `ProductBatch` | 5. Order -> `ORD-...` (not PK) | 6. Ordered Qty -> `OrderItem.qty` | 7. Received/Accepted Qty -> `GoodsReceiptItem.accepted_quantity` (+ damaged/rejected) | 8. Supplier Bill -> `PurchaseInvoice.invoice_number` + attachment preview | 9. Bill Sahi Hai? -> Green/Yellow/Red Traffic Light | 10. Difference -> Item-by-item delta + 1-line Hindi summary | 11. Paid -> Sum of linked `SupplierPayment` + `SupplierAdvanceAdjustment` | 12. Balance Payable -> Live `invoice_balance_due` | 13. What Next? -> Single primary CTA (`"Bill Upload Karo"` / `"Fark Suljhao"` / `"Confirm Karo"` / `"Payment Karo"`).

### B. Main Dashboard Hub Integration (`#procurement-supplier-master-hub`)
- Keep Steps 1–10 layout intact inside `accounts/templates/accounts/dashboard.html:1224-1520`.
- Extend Operational Flow Bar to **Steps 9–11**: `9. Supplier Bill -> 10. Hisaab Check & Exception -> 11. Khata & Payment`.
- Surface 4 non-technical KPIs in Overview Scorecard: *Bill Aana Baaki (Unbilled GRNs)*, *Fark Mein Roke Bills (Mismatches)*, *Confirm Karne Ke Liye Taiyar (Green Bills)*, *Is Hafte Payment Due*.

---

## 7. SECTION 14 — FINAL ARCHITECTURE DECISION & READINESS ASSESSMENT

### Final Decision: **`CONDITIONAL — READY FOR DESIGN APPROVAL & PHASED IMPLEMENTATION (DO NOT RELEASE AS-IS)`**

*(Audit is complete and safe to approve for Phase 11A–11E implementation; current existing Step 11/matching code is NOT ready for end-user rollout until `BE-01/02/12` and `FE-01/02` are remediated.)*

### 10-Point Audit Assessment Breakdown

| # | Dimension | Rating / Status | Core Evidence & Rationale |
|---|---|---|---|
| **1** | **Architecture Reuse & Domain Fit** | **STRONG (8.5/10)** | Canonical domain entities (`Party`, `Order`, `GoodsReceiptNote`, `ProductBatch`, `PurchaseInvoice`, `ThreeWayMatch`, `SupplierPayment`, `ReturnNote`, `LedgerTransaction`) already exist and map cleanly cleanly once connected. |
| **2** | **Non-Technical Hindi/Hinglish UX** | **GAP / CONDITIONAL (2/10 Current -> 9/10 Designed)** | Existing templates use raw PKs and English accounting jargon with zero guided workflow or Bill Entry UI; 7-stage design resolves this cleanly. |
| **3** | **End-to-End Business Traceability** | **PARTIAL / CONDITIONAL (4/10 Current)** | Forward/backward links break between `GoodsReceiptNote`, `PurchaseInvoice`, `SupplierPayment`, and `ReturnNote` (only linked indirectly via single-PO `ThreeWayMatch`). |
| **4** | **3-Way Matching Accuracy** | **CRITICAL BUG (Fail on Tax/Multi-GRN)** | Live DB proves `INV-SUPP-TAX-ERR` (`18% GST`, `₹7,080` vs `₹6,000`) falsely passed as `matched`. Missing freight, discount, under-billing, unordered items, cumulative billing, and multi-GRN support. |
| **5** | **GL, Stock & Period Integrity** | **CONDITIONAL (High Double-GL Risk)** | `sync_gl_transaction` and `FinancialPeriod` locks are solid, but `commerce.Invoice` signal (`gl_post_invoice`) vs `ThreeWayMatchingService` creates double-GL hazard in automation flow; stock correctly isolated in GRN. |
| **6** | **Payables & Debit Note Alignment** | **GAP / CONDITIONAL** | `SupplierPayment` has no bill link or hold-gate; `ReturnNote` links only to `commerce.Invoice` and deducts stock unconditionally. |
| **7** | **25 Real-World Exception Coverage** | **DESIGNED (100% Mapped)** | All 25 shopkeeper scenarios (over/under qty & rate, GST errors, damaged goods, multi-GRN, multi-bill, advances, duplicates, non-PO, closed periods, bounced cheques) cleanly mapped in `STEP11_EXCEPTION_HANDLING_DESIGN.md`. |
| **8** | **Tenant Security, RBAC, APGS, ABAC & SoD** | **CRITICAL BLOCKER IN API/VIEWS** | `PurchaseDraftRetrieveAPI:77` has `permissions.PermissionDenied` 500 bug; `views_grn_workflow.py` matching/GL views lack APGS/ABAC & creator != approver SoD. Must fix in Phase 11A/11B. |
| **9** | **Dashboard, Portal & Mobile Accessibility** | **GAP / CONDITIONAL** | Hidden from sidebar, truncated at Step 8 on Master Dashboard, missing mobile card layouts & native `confirm()` popups; supplier portal points to wrong invoice model. |
| **10** | **Implementation Risk & Phasing** | **LOW RISK WHEN PHASED (11A–11E)** | Incremental 5-phase plan closes security/accounting defects first (`11A–11B`) before building simple UI (`11C–11D`) and running full 19-category verification (`11E`), keeping Steps 1–10 intact and Steps 12–16 locked. |

---

## 8. Recommended Immediate Next Action (Upon User Approval)

When the user authorizes starting **Step 11 Implementation**:
1. Execute **Phase 11A & 11B first** (fix `PurchaseDraftRetrieveAPI`, unify single GL posting path, fix `ThreeWayMatchingService` GST/discount/freight/multi-GRN/cumulative matching + SoD + RBAC/APGS/ABAC, link `SupplierPayment` & `ReturnNote`).
2. Execute **Phase 11C & 11D** (build simple Hindi/Hinglish `PurchaseInvoice` entry/OCR/list/detail screens, upgrade matching templates, add `_procurement_trace_chain.html`, update sidebar, Master Dashboard, and Supplier Portal).
3. Execute **Phase 11E** (full 19-category Django/API + two-tenant desktop/mobile Playwright acceptance audit).
