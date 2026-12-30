# STEP 11 — SIMPLE USER END-TO-END FLOW (NON-TECHNICAL + COMPLETE TRACEABILITY)

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Audience:** Shopkeepers, godown supervisors, wholesale distributors, billing staff with basic smartphone/Hindi/Hinglish literacy  

---

## 1. Design Philosophy: Zero Accounting Jargon on Screen

A shopkeeper or godown manager thinks in simple real-world steps, not ERP terms:

| Accounting / ERP Term (AVOID AS PRIMARY LABEL) | Plain Hindi / Hinglish Business Language (USE ON UI) | Helper Subtitle (Optional Micro-Copy) |
|---|---|---|
| Three-Way Reconciliation | **Hisaab Milao (Order vs Maal vs Bill)** | Order, aaya hua maal, aur supplier ka bill barabar hai ya nahi |
| Purchase Order (PO) | **Maal ka Order (PO)** | Humne kitna maal aur kis rate par mangwaya tha |
| Goods Receipt Note (GRN) | **Maal Aane ki Parchi (GRN)** | Godown mein kitna sahi maal aaya |
| Supplier Invoice / Vendor Bill | **Supplier ka Bill** | Supplier ne jo pakka bill bheja hai |
| Physical Landed Value | **Aaye Maal ki Sahi Keemat** | Sahi maal × tay rate (+ tax) |
| Tax Variance / Price Variance | **Rate ya GST ka Fark** | Bill mein rate ya tax order se alag hai |
| Segregation of Duties / Exception Approval | **Malik / Manager ki Manzoori** | Fark hone par bill aage badhane ki permission |
| Post Financials / GL Voucher | **Khata & Hisaab Confirm Karo** | Supplier ke khate mein pakki entry aur bill payment ke liye taiyar |
| Debit Note / Adjustment | **Katauti Parchi (Debit Note)** | Kam maal ya zyada rate ki wajah se bill mein katauti |
| Accounts Payable / Disbursement | **Baaki Paisa / Payment Karo** | Kitna paisa dena baaki hai aur kab tak |

---

## 2. The 7-Stage Simple User Journey

### Stage 1 — **Maal Mangaya** *(Purchase Order — Existing Step 9)*
- **What the user sees:** *"Kisko order diya, kaun sa item, kitni quantity, kis rate par, aur kis dukaan/godown mein aayega?"*
- **Existing System Link:** `commerce.Order(order_type="PURCHASE")` (`ORD-...`).
- **Simple Trace Card Shown:** Order No. (`ORD-2026-...`), Supplier Name, Warehouse Name, Expected Date, Ordered Total (₹).
- **Next Action Button:** `"Maal Aane Par Entry Karein (GRN)"` -> moves to Stage 2.

### Stage 2 — **Maal Aaya** *(Goods Receipt & Check — Existing Step 10)*
- **What the user sees:** *"Truck/tempo se kitna maal aaya? Kitna sahi hai, kitna toota/kharab hai, kis rack/batch mein rakha?"*
- **Existing System Link:** `GoodsReceiptNote` (`GRN-...`), `GoodsReceiptItem`, `ProductBatch`, `warehouse.Stock`, `StockLedger`.
- **What happens automatically:** Sahi (`accepted`) maal turant godown stock mein chadh jata hai. **Abhi paise ki entry nahi hui** (kyunki supplier ka pakka bill abhi check hona baaki hai).
- **Next Action Button:** `"Supplier ka Bill Dalen / Upload Karein"` -> moves to Stage 3.

### Stage 3 — **Supplier ka Bill Aaya** *(Bill Capture — MISSING UI IN CURRENT REPO)*
- **What user can do (3 easy ways):**
  1. **Photo / PDF Upload (Sabse Aasan):** Mobile camera ya PDF upload karo (`InvoiceSource OCR`), computer apne aap supplier, bill number, item, rate aur GST padh lega (`PurchaseDraft`), user bas milaan karke OK dabaye.
  2. **Order / GRN se 1-Click Bill Banao:** User apna PO ya GRN chune -> saari items aur quantity pehle se bhari milengi -> bas supplier ka Bill Number, Bill Date aur koi alag rate/bhadha ho toh badle!
  3. **Quick Manual Entry:** Agar bina PO ke chhota bill aaya ho (exception path), toh simple form se enter kare.
- **Simple Checks Done Automatically:** Kya ye **same Supplier + same Bill Number** pehle se enter toh nahi hai? (*Duplicate Bill Alert!*)
- **Next Action Button:** `"Hisaab Milao (Check Bill)"` -> moves to Stage 4.

### Stage 4 — **Hisaab Milao** *(3-Way Match — Auto-Check)*
- **Visual Traffic-Light Comparison Card (3 Columns Side-by-Side):**
  - Column 1: **Mangaya Tha (Order)** -> `Qty`, `Rate`, `GST%`, `Total`
  - Column 2: **Godown Mein Aaya (GRN)** -> `Sahi Qty`, `Toota/Wapas Qty`, `Batch/Location`
  - Column 3: **Supplier Bill Mein Likha (Bill)** -> `Billed Qty`, `Billed Rate`, `GST%`, `Transport/Discount`, `Bill Total`
- **Traffic Light Outcome:**
  - 🟢 **HARI JHANDI — "Sab Bilkul Sahi Hai"** *(Order = Aaya Maal = Bill)* -> User 1 click mein Stage 6 par ja sakta hai.
  - 🟡 **PEELI JHANDI — "Halka Fark Hai / Check Zaroori"** *(Chhota fark tolerance ke andar, ya partial delivery)* -> Clean explanation ke saath Stage 5.
  - 🔴 **LAAL JHANDI — "Bill Mein Galti / Fark Hai — Payment Roka Gaya"** *(Zyada quantity, zyada rate, galat GST, duplicate bill, ya bina maal aaye bill)* -> Automatically Stage 5 par bheja jayega aur payment block rahegi!

### Stage 5 — **Fark Samjhao** *(Mismatch Explanation in Plain Hindi/Hinglish)*
Instead of showing `price_variance: +450.00` or `TAX_MISMATCH`, the screen explains **exact item-by-item truth in 1 line**:
- Example (Quantity Fark): *"Order 100 dabbe ka tha, godown mein 90 sahi aaye, par supplier ne 100 dabbo ka bill bheja hai (10 dabbe zyada = ₹1,200 ka fark)."*
- Example (Rate Fark): *"Aata 50kg ₹1,500 ke rate par tay hua tha, bill ₹1,650 lagaya hai (₹150/bag zyada)."*
- Example (GST Fark): *"GST 5% tay tha, bill mein 18% lagaya hai (₹1,080 extra tax)."*
- **Simple Guided Choices for the User (No Confusion):**
  1. `"Toota/Kam Maal ke liye Katauti Parchi Banao"` *(Create Debit Note / Adjust Payable)*
  2. `"Supplier se Sahi Bill Mangwao"` *(Put Bill on Hold & Notify via Portal/WhatsApp)*
  3. `"Malik / Manager ko Approval ke liye Bhejo"` *(Escalate Exception with Reason — Creator cannot approve own mismatch!)*

### Stage 6 — **Bill Confirm Karo** *(Khata & Payment Unlock)*
- **Pre-Check Before Confirm:** Only enabled when **Green Match** OR **Manager/Owner Approval (`is_exception_approved=True`)** is complete, AND period is Open.
- **Confirmation Preview (Plain Language):**
  - *"Is bill ko confirm karne par:"*
  - `Supplier` (e.g., Sharma Traders) ke khate mein **₹10,000** dene baki dikhenge.
  - Stock pehle hi Godown `Main Warehouse` mein `GRN-0042` se chadh chuka hai (dobara stock nahi badhega!).
  - Agar pehle se advance diya tha toh ₹2,000 adjust karne ka option dikhega.
- **Single Action:** Button `"Pakka Confirm Karo (Khate Mein Jodo)"` -> posts 1 balanced `LedgerTransaction` (`PURCHASE_INVOICE`) and marks bill **Payment Ke Liye Taiyar**.

### Stage 7 — **Payment & Settlement** *(Existing `SupplierPayment` + `AdvancedSupplierPaymentService`)*
- **What the user sees:**
  - **Bill Total:** ₹10,000
  - **Advance / Katauti Adjusted:** -₹2,000
  - **Abhi Dena Baaki (Payable):** ₹8,000 *(Due Date: 15 Dec 2026)*
  - **Action:** `"Abhi Payment Karo (Cash / UPI / Bank / Cheque)"`
- **Guardrail:** Agar bill **Laal Jhandi (Blocked)** hai, toh Payment screen par clear warning aur **Pay Button Disabled** dikhega jab tak fark sulajh na jaye.

---

## 3. How the 13 Mandatory User Questions Are Answered on Screen

Every detail/match screen includes a simple **"Poori Kahani Ek Nazar Mein" (Complete Trace)** header + collapsible card answering all 13 questions:

| # | User Question | Exact Live Answer Source in DB | Current Status in Repo |
|---|---|---|---|
| 1 | **What is this item?** | `OrderItem.product` / `PurchaseItem.product.name`, SKU, photo | Partially shown (no photo/plain name on match page) |
| 2 | **Who supplied it?** | `PurchaseInvoice.supplier` (`khataapp.Party` name, mobile, GSTIN) | Shown on GRN/PO, weak link on match page |
| 3 | **Which business owns it?** | `owner` (`User` / Business Profile name & GSTIN) + Tenant guard | Internal DB only; not shown visibly in header badge |
| 4 | **Where is it stored?** | `GoodsReceiptNote.warehouse.name` + `ProductBatch.batch_number` / rack | Shown on GRN only; missing on Match & Invoice views |
| 5 | **Which order was used to purchase it?** | `commerce.Order.invoice_number` (`ORD-...`) clickable badge | Shown as raw `PO #481` PK! |
| 6 | **How much quantity was ordered?** | `OrderItem.qty` (per item & total) | Only aggregated inside `ThreeWayMatchingService` |
| 7 | **How much quantity was actually received?** | `GoodsReceiptItem.accepted_quantity` (+ `rejected_qty` / `damaged_qty`) | Missing breakdown on `match_detail.html` |
| 8 | **Which bill was received from the supplier?** | `PurchaseInvoice.invoice_number`, `invoice_date`, `InvoiceSource.file` preview | `PurchaseInvoice` page does not exist! Only ID shown on dashboard |
| 9 | **Is the bill correct?** | `ThreeWayMatch.status` translated to Green/Yellow/Red Hindi badge | Shows technical enum badges (`Quantity Mismatch`, `Matched`) |
| 10 | **What is the difference between ordered, received, and billed quantity?** | Line-by-line delta columns: `Ordered - Accepted`, `Billed - Accepted`, `Rate Diff`, `GST Diff` | Currently broken for GST & under-billing; no plain-word explanation |
| 11 | **How much money has been paid?** | Sum of `SupplierPayment` + `SupplierAdvanceAdjustment` against bill/PO | **Missing** from PO, GRN, and Match views |
| 12 | **How much money is still payable?** | `bill_payable_balance` (`approved_invoice_total - debit_notes - paid - advance_adj`) | Only `Order.due_amount` exists; disconnected from `PurchaseInvoice` |
| 13 | **What should the user do next?** | Dynamic Next-Step Action Banner (`"Bill Upload Karo"`, `"Fark Suljhao"`, `"Manager Approval Bhejo"`, `"Payment Karo"`, `"Sab Complete"`) | Completely missing; user sees dead-end tables |

---

## 4. Visual Traceability Chain Component (For Every Order, GRN, Bill, Batch & Ledger Screen)

Every procurement and payment page must display a **single clickable 6-step breadcrumb pill bar**:

```text
[1. Business: Maa Kali Store]
   ──> [2. Supplier: Sharma Traders]
   ──> [3. Order: ORD-2026-0041 ✓]
   ──> [4. Maal Aaya: GRN-2026-0042 (Batch B-09 @ Main Godown) ✓]
   ──> [5. Supplier Bill: SH-884 (🔴 Rate + GST Fark)]
   ──> [6. Khata & Payment: Pending Confirm | ₹0 Paid / ₹7,080 Pending]
```

**Mobile Behaviour:** Collapses cleanly into a vertical timeline stepper with large tap targets (`min-height: 44px`), color icons, and zero horizontal table overflow.

---

## 5. Same-Page Inspection: Hover Preview, Left History Panel & Center Detail Modal

A non-technical shopkeeper should **never lose their open list, search box, filters, or half-filled form** just to check an Order, GRN, or Supplier balance. Every document number, party name, product, batch, payment, or ledger reference works seamlessly on the same page (see [BILLENTRA_GLOBAL_CLICKABLE_RECORDS_HISTORY_POPUP_UX_SPEC.md](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/BILLENTRA_GLOBAL_CLICKABLE_RECORDS_HISTORY_POPUP_UX_SPEC.md)):

### A. 3-Layer In-Page Inspection
1. **Hover / Tap Quick Preview (`250ms` hover or info tap on mobile):**
   - Hovering over **`Sharma Traders`** shows Contact, Address, Total Purchases, Outstanding Payable in 1 small card.
   - Hovering over **`ORD-2026-0041`** shows Supplier, Date, Total Qty, Total ₹, Current Status.
   - Hovering over **`SH-884`** shows Supplier, Bill Amount, Paid ₹, Remaining ₹, Matching Status (`🟢 Sab Sahi` / `🔴 Fark Hai`).
2. **Left History Panel (Entity Timeline — e.g., Click Supplier Name / Product Name):**
   - Opens on the left side (`420px` desktop / full-width mobile) without reloading the page.
   - Answers in plain Hindi/Hinglish:
     - **Kis supplier se kharida?** *(Supplier profile, GSTIN, mobile)*
     - **Maal kab aaya?** *(All GRNs, dates & warehouse racks/batches)*
     - **Kitna maal baaki hai?** *(Pending POs / Open unbilled qty)*
     - **Bill sahi hai ya nahi?** *(Matched vs Mismatch Hold bills)*
     - **Kitna paisa diya? / Kitna paisa dena baaki hai?** *(Paid, Advance Adjusted, Outstanding Payable, Debit Notes)*
3. **Center Detail Modal (Particular Record — e.g., Click `ORD-...`, `GRN-...`, `SH-884`, Voucher, Payment, Batch):**
   - Opens cleanly beside the Left History Panel (`>= 1200px` desktop) displaying human-readable document numbers (`ORD-2026-0041`, never raw PKs as main heading), item rates, GST, created/approved by, audit events, and `"Is transaction ka poora hisaab dekhein."`
   - Clicking **GRN** inside a **PO Modal** transitions in-place to the GRN with **`← Wapas PO`** at the top — keeping the **Left Supplier History Panel** open and returning to the exact original Supplier Invoice page when closed!
