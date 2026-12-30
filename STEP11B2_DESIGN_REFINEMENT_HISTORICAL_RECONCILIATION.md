# STEP 11B-2 DESIGN REFINEMENT — HISTORICAL VOUCHER & STOCK RECONCILIATION

**Project:** JaisTech ERP / Billentra  
**Primary Database (`db.sqlite3`) SHA-256:** `e7c81490debc0029788615fe512ce8a2e331bef3dc06b8d0c6fda37113c7b64f`  
**Constraint:** ZERO records modified, deleted, or reversed during Stage 1 or Phase 11B migrations.  

---

## 1. Record-by-Record Evidence Ledger (`owner=320` / `tenant_step5_a` / `Party 278`)

### 1.1 Historical Purchase GL Vouchers (`LedgerTransaction 805–811`)

| `LedgerTransaction.id` | Timestamp | Reference Type & ID | Reference No | Narration | `PURCHASE` (`account_id=423`) DR | `PARTY_278` (`account_id=422`) CR | Source `PurchaseInvoice` | Source `ThreeWayMatch` | Classification |
|---|---|---|---|---|---:|---:|---|---|---|
| **`805`** | `2026-11-26 11:52:58` | `procurement.PurchaseInvoice` `#2` | `INV-SUPP-MATCH-01` | `MATCH-2026-27-00001` | ₹6,000.00 | ₹6,000.00 | **Missing (Deleted)** | **Missing (Deleted)** | Orphaned test-run voucher |
| **`806`** | `2026-11-26 11:54:15` | `procurement.PurchaseInvoice` `#5` | `INV-SUPP-MATCH-01` | `MATCH-2026-27-00004` | ₹6,000.00 | ₹6,000.00 | **Missing (Deleted)** | **Missing (Deleted)** | Orphaned test-run voucher |
| **`807`** | `2026-11-26 13:30:17` | `procurement.PurchaseInvoice` `#10` | `INV-SUPP-MATCH-01` | `MATCH-2026-27-00008` | ₹6,000.00 | ₹6,000.00 | **Missing (Deleted)** | **Missing (Deleted)** | Orphaned test-run voucher |
| **`808`** | `2026-11-26 13:58:34` | `procurement.PurchaseInvoice` `#14` | `INV-SUPP-MATCH-01` | `MATCH-2026-27-00012` | ₹6,000.00 | ₹6,000.00 | **Missing (Deleted)** | **Missing (Deleted)** | Orphaned test-run voucher |
| **`809`** | `2026-11-26 14:16:53` | `procurement.PurchaseInvoice` `#18` | `INV-SUPP-MATCH-01` | `MATCH-2026-27-00016` | ₹6,000.00 | ₹6,000.00 | **Missing (Deleted)** | **Missing (Deleted)** | Orphaned test-run voucher |
| **`810`** | `2026-11-26 14:55:11` | `procurement.PurchaseInvoice` `#22` | `INV-SUPP-MATCH-01` | `MATCH-2026-27-00020` | ₹6,000.00 | ₹6,000.00 | **Missing (Deleted)** | **Missing (Deleted)** | Orphaned test-run voucher |
| **`811`** | `2026-11-27 06:09:38` | `procurement.PurchaseInvoice` `#26` | `INV-SUPP-MATCH-01` | `MATCH-2026-27-00024` | ₹6,000.00 | ₹6,000.00 | **Live `id=26` (`approved`)** | **Live `id=25` (`Order=481, GRN=42`)** | **Valid Active Voucher** |

*Note:* Notice PK gaps in `purchase_invoices` (`1..8` absent, `9` = `owner=1`, `10..25` absent, `26..29` = `owner=320`) confirm 6 earlier automated runs on `2026-11-26` created `PurchaseInvoice` sets (`#2, #5, #10, #14, #18, #22`) and `ThreeWayMatch` records that were subsequently deleted from `purchase_invoices` / `procurement_three_way_matches` / `procurement_goods_receipt_notes`, while `LedgerTransaction` & `StockLedger` persisted!

### 1.2 Corresponding Historical `StockLedger 209–217`

| `StockLedger.id` | Timestamp | Reference Type & ID | `reference_line_id` | Product & Warehouse | Movement & Qty | Linked GL Voucher Window | Source GRN Status |
|---|---|---|---|---|---|---|----|
| `209` | `2026-11-26 11:50:59` | `procurement.GoodsReceiptNote` `#6` | `8` | `prod=149`, `wh=7` | `IN 6` | Prior run (`11:50:59`) | **Deleted** |
| `210` | `2026-11-26 11:52:58` | `procurement.GoodsReceiptNote` `#12` | `16` | `prod=149`, `wh=7` | `IN 6` | Matches `TXN 805` (`11:52:58`) | **Deleted** |
| `211` | `2026-11-26 11:54:14` | `procurement.GoodsReceiptNote` `#15` | `20` | `prod=149`, `wh=7` | `IN 6` | Matches `TXN 806` (`11:54:15`) | **Deleted** |
| `213` | `2026-11-26 13:30:17` | `procurement.GoodsReceiptNote` `#26` | `32` | `prod=149`, `wh=7` | `IN 6` | Matches `TXN 807` (`13:30:17`) | **Deleted** |
| `214` | `2026-11-26 13:58:34` | `procurement.GoodsReceiptNote` `#30` | `37` | `prod=149`, `wh=7` | `IN 6` | Matches `TXN 808` (`13:58:34`) | **Deleted** |
| `215` | `2026-11-26 14:16:53` | `procurement.GoodsReceiptNote` `#34` | `42` | `prod=149`, `wh=7` | `IN 6` | Matches `TXN 809` (`14:16:53`) | **Deleted** |
| `216` | `2026-11-26 14:55:11` | `procurement.GoodsReceiptNote` `#38` | `47` | `prod=149`, `wh=7` | `IN 6` | Matches `TXN 810` (`14:55:11`) | **Deleted** |
| `217` | `2026-11-27 06:09:38` | `procurement.GoodsReceiptNote` `#42` | `52` | `prod=149`, `wh=7` | `IN 6` | Matches `TXN 811` (`06:09:38`) | **Live (`GRN-2026-27-00030`)** |

*(Row `212` (`2026-11-26 12:00:15`) belongs cleanly to `owner=1`, `GRN #17`, `prod=147`, `IN 10` — not orphaned.)*

---

## 2. Read-Only Reconciliation Protocol & Governance Requirements

1. **Zero Silent Historical Mutation:** Phase 11B-2 code and migrations will **NOT** delete, update, or auto-reverse `TXN 805–810` or `StockLedger 209–216`.
2. **Evidence Required Before Any Future Financial-Owner Adjustment:**
   - Read-only reconciliation export (`audit_procurement_gl_reconciliation --owner 320 --json`) confirming:
     1. Zero `PurchaseInvoice` records exist for `id IN {2, 5, 10, 14, 18, 22}`.
     2. Zero `GoodsReceiptNote` records exist for `id IN {6, 12, 15, 26, 30, 34, 38}`.
     3. No `SupplierPayment` in `khataapp_supplierpayment` settled those `₹36,000` vouchers (`Party 278` balance statement check).
     4. Physical warehouse count for `Product 149 @ Warehouse 7` (confirming physical units on shelf: `6` vs `48`).
     5. Financial Period for `2026-11-26` is `OPEN` (or explicitly reopened by authorized controller).
3. **Explicit Financial-Owner Approval & Non-Destructive Correction Method (If Authorized Later):**
   - Signed authorization from `tenant_step5_a` (`owner=320`) / finance controller citing exact voucher IDs `805–810` and `StockLedger 209–216`.
   - Record an explicit **compensating `JournalVoucher`** (`DR PARTY_278 ₹36,000.00 / CR PURCHASE ₹36,000.00`, narration citing `Compensating reversal of orphaned pre-11B vouchers TXN 805-810`) and an explicit **stock adjustment `OUT` (`42` units)** — preserving `TXN 805–810` and `StockLedger 209–216` intact in the immutable audit log.
