# STEP 11B — EXISTING DATA & FINANCIAL BASELINE REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Database Audited (Read-Only):** `db.sqlite3` (`file:db.sqlite3?mode=ro`)  
**DB Integrity & Hash:** `PRAGMA integrity_check: ok` | SHA-256 `e7c81490debc0029788615fe512ce8a2e331bef3dc06b8d0c6fda37113c7b64f`  
**Audit Date:** 2026-11-28 *(Zero rows modified or repaired during audit)*

---

## 1. Authoritative Read-Only Baseline Counts (`db.sqlite3`)

| Entity / Table | Row Count | Key Aggregate / Breakdown Verified |
|---|---:|---|
| `purchase_invoices` | `5` | `id=9` (`INV-SHADAB-01`, `draft`), `26` (`INV-SUPP-MATCH-01`, `approved`), `27` (`INV-SUPP-QTY-ERR`, `draft`), `28` (`INV-SUPP-PRICE-ERR`, `draft`), `29` (`INV-SUPP-TAX-ERR`, `draft`) |
| `purchase_items` | `5` | 1 line item per `PurchaseInvoice` (`id=9, 26, 27, 28, 29`) |
| `invoice_sources` / `purchase_drafts` / `purchase_draft_items` | `0` / `0` / `0` | No active OCR/WhatsApp capture records in primary DB |
| `procurement_goods_receipt_notes` | `23` | `accepted` + stock posted: `6`; `partially_accepted` + stock posted: `11`; `draft` (`is_stock_posted=0`): `4`; `hold` (`is_stock_posted=0`): `2` |
| `procurement_goods_receipt_items` | `42` | `0` quantity-partition mismatches across inspected/accepted GRNs (`acc+rej+dmg+sht+hld == rcv`) |
| `procurement_product_batches` | `34` | `status='active'`: `34`, total `accepted_quantity = 1091`, `available_quantity = 1091`, `0` negative available quantities |
| `procurement_three_way_matches` | `5` | `id=8` (`quantity_mismatch`), `25` (`matched`, `is_posted=1`, `txn=811`), `26` (`quantity_mismatch`), `27` (`matched`, `is_exception_approved=1`), `28` (`matched` **with `₹1,080` tax variance!**) |
| `procurement_match_discrepancies` | `3` | `id=5` (Match `8`, unordered item), `id=14` (Match `26`, `4` qty excess), `id=15` (Match `27`, `₹200` unit rate variance) |
| `commerce_order` / `commerce_orderitem` | `382` / `395` | `0` `commerce_invoice` records attached to `PURCHASE` orders (`cnt: 0`); `220` purchase orders have no `PurchaseInvoice` row |
| `commerce_invoice` / `commerce_payment` / `commerce_stock` | `149` / `155` / `22` | Sales invoices / customer receipts intact |
| `khataapp_party` | `246` | Customer & supplier register intact |
| `khataapp_supplierpayment` | `230` | `completed` non-advance: `16` (`₹2,10,000`), `completed` advances: `198` (`₹27,96,500`), `cancelled`: `16` (`₹1,60,000`); `0` negative `advance_balance`; `0` unlinked non-advance payments |
| `khataapp_supplieradvanceadjustment` | `110` | `active`: `78` (`₹11,67,000`), `reversed`: `32` (`₹1,23,000`) |
| `khataapp_supplieradvancerefund` | `69` | Intact |
| `ledger_ledgeraccount` | `238` | GST accounts present: `OUTPUT_GST` (9 rows, `Cr 4500`), `OUTPUT_GST_18` (53 rows, `Cr 3086.46`), `OUTPUT_GST_5` (3 rows, `Cr 43.60`). **`0` `INPUT_GST*` accounts.** |
| `ledger_ledgertransaction` / `ledger_ledgerentry` | `592` / `1240` | `0` unbalanced transactions (`DR != CR`), `0` header-vs-entry mismatches, `0` duplicate keys on `(owner, voucher_type, reference_type, reference_id)` |
| `ledger_stockledger` | `185` | `commerce.Invoice (OUT)`: `146` lines (`218` qty); `procurement.GoodsReceiptNote (IN)`: `39` lines (`1,118` qty); `0` posted GRNs missing `StockLedger` |
| `ledger_returnnote` / `ledger_returnnoteitem` / `ledger_financialperiod` | `0` / `0` / `0` | No debit/credit notes or closed financial periods currently present in DB |

---

## 2. Specific Inconsistent, Orphaned & Anomalous Records Identified

1. **Unflagged Tax Discrepancy (`PurchaseInvoice id=29` / `ThreeWayMatch id=28`):**
   - `PurchaseInvoice id=29` (`INV-SUPP-TAX-ERR`, `owner=320`, PO `481`, GRN `42`): `6` qty @ `₹1,000` + `18% GST` = `₹7,080` against PO `481` (`tax_percent=0, tax_amount=0`) & GRN `42` (`grn_landed_total = 6,000`).
   - `ThreeWayMatch id=28` (`MATCH-2026-27-00027`) erroneously holds `status='matched'`, `tax_variance=0`, `price_variance=0`, `quantity_variance=0`, `net_variance=1080`, `is_exception_approved=0`, and **`0` `MatchDiscrepancy` rows**.
2. **Multi-Invoice Over-Matching Against Single GRN (`PO 481` / `GRN 42`):**
   - `GRN 42` (`GRN-2026-27-00030`, `owner=320`) received `8` units (`accepted=6`, `rejected=1`, `damaged=1`), yet **4 separate `PurchaseInvoice` records (`26, 27, 28, 29`)** totaling **`28` billed units** (`6 + 10 + 6 + 6`) are all matched against `GRN 42` without cumulative invoiced quantity tracking!
3. **Orphaned Purchase GL Vouchers (`LedgerTransaction id=805..810`):**
   - Querying `ledger_ledgertransaction WHERE voucher_type='purchase_invoice'` reveals **`7` vouchers (`id=805..811`, `₹42,000` total)** under `owner=320`, all referencing `'procurement.PurchaseInvoice'` / `'INV-SUPP-MATCH-01'`:
     - **`805, 806, 807, 808, 809, 810` (`₹6,000` each = `₹36,000`)** point to **non-existent `PurchaseInvoice.id` values (`2, 5, 10, 14, 18, 22`)** left behind when historical test invoices/matches were deleted without reversing or protecting GL vouchers.
     - Only **`811` (`₹6,000`)** links cleanly to live `PurchaseInvoice id=26` / `ThreeWayMatch id=25` (`MATCH-2026-27-00024`), whose entries are `DR PURCHASE 6000` / `CR PARTY_278 6000`.
4. **Invalid Enum Value in Persisted Status (`PurchaseInvoice id=26`):**
   - Stored `status = 'approved'`, which is invalid under `PurchaseInvoice.Status` (`draft, duplicate, posted, failed`).
5. **Unpopulated Variance Breakdown Fields (`procurement_three_way_matches`):**
   - All `5` matches store `price_variance = 0` and `quantity_variance = 0` (even Match `26` with `net_variance=4000` and Match `27` with `net_variance=1200`), proving those columns are never written by `perform_match`.
6. **Supplier Disbursements Without Posted 3-Way Match:**
   - `10` Purchase `Order`s have **`₹2,50,000`** in `SupplierPayment` disbursements while having **`0` posted `ThreeWayMatch`** records (`Order` `382` & `481` currently have `0` payments).
7. **GRN Receiver == Inspector SoD Collisions:**
   - `10` of `23` GRNs have `receiving_employee_id == inspection_employee_id` (`same_receiver_inspector_grns = 10`).

*(No records were altered, repaired, or backfilled during Stage 1.)*
