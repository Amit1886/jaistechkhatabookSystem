# STEP 11B-2 — HISTORICAL VOUCHER RECONCILIATION (READ-ONLY)

**Project:** JaisTech ERP / Billentra  
**Primary Database (`db.sqlite3`) SHA-256:** `e7c81490debc0029788615fe512ce8a2e331bef3dc06b8d0c6fda37113c7b64f`  
**Mode:** Strictly Read-Only Forensics (ZERO deletes, reversals, or edits performed)  

---

## 1. Forensics of `LedgerTransaction` `805–811` (`owner=320`, `tenant_step5_a`, `Party 278`)

All 7 `voucher_type = 'purchase_invoice'` vouchers in `db.sqlite3` belong to `owner_id = 320` (`tenant_step5_a`) and supplier `Party id = 278` (`Apex Industrial Supplies T1`).

| `LedgerTransaction.id` | Date / Created Timestamp | `reference_type` & `reference_id` | Match Code (in Narration) | Debit Account (`PURCHASE`) | Credit Account (`PARTY_278`) | Backing `PurchaseInvoice` Row? | Backing `ThreeWayMatch` Row? | Classification & Confidence |
|---|---|---|---|---:|---:|---|---|---|
| **`805`** | `2026-11-26 11:52:58` | `procurement.PurchaseInvoice` `#2` (`INV-SUPP-MATCH-01`) | `MATCH-2026-27-00001` | ₹6,000.00 | ₹6,000.00 | **NO (Deleted)** | **NO (Deleted)** | **Orphaned / Duplicated Pre-11B Test Voucher (High)** |
| **`806`** | `2026-11-26 11:54:15` | `procurement.PurchaseInvoice` `#5` (`INV-SUPP-MATCH-01`) | `MATCH-2026-27-00004` | ₹6,000.00 | ₹6,000.00 | **NO (Deleted)** | **NO (Deleted)** | **Orphaned / Duplicated Pre-11B Test Voucher (High)** |
| **`807`** | `2026-11-26 13:30:17` | `procurement.PurchaseInvoice` `#10` (`INV-SUPP-MATCH-01`) | `MATCH-2026-27-00008` | ₹6,000.00 | ₹6,000.00 | **NO (Deleted)** | **NO (Deleted)** | **Orphaned / Duplicated Pre-11B Test Voucher (High)** |
| **`808`** | `2026-11-26 13:58:34` | `procurement.PurchaseInvoice` `#14` (`INV-SUPP-MATCH-01`) | `MATCH-2026-27-00012` | ₹6,000.00 | ₹6,000.00 | **NO (Deleted)** | **NO (Deleted)** | **Orphaned / Duplicated Pre-11B Test Voucher (High)** |
| **`809`** | `2026-11-26 14:16:53` | `procurement.PurchaseInvoice` `#18` (`INV-SUPP-MATCH-01`) | `MATCH-2026-27-00016` | ₹6,000.00 | ₹6,000.00 | **NO (Deleted)** | **NO (Deleted)** | **Orphaned / Duplicated Pre-11B Test Voucher (High)** |
| **`810`** | `2026-11-26 14:55:11` | `procurement.PurchaseInvoice` `#22` (`INV-SUPP-MATCH-01`) | `MATCH-2026-27-00020` | ₹6,000.00 | ₹6,000.00 | **NO (Deleted)** | **NO (Deleted)** | **Orphaned / Duplicated Pre-11B Test Voucher (High)** |
| **`811`** | `2026-11-27 06:09:38` | `procurement.PurchaseInvoice` `#26` (`INV-SUPP-MATCH-01`) | `MATCH-2026-27-00024` | ₹6,000.00 | ₹6,000.00 | **YES (`id=26`, `status='approved'`)** | **YES (`id=25`, `is_posted=1`, `order_id=481`, `grn_id=42`)** | **Valid Active Live Record Voucher (High)** |

**Financial Impact on `owner=320` / `Party 278`:**
- Active bill liability (`TXN 811`): **₹6,000.00**
- Orphaned repeated test-run liability (`TXN 805–810`): **₹36,000.00** (`6 × ₹6,000.00`)
- Cumulative posted `PURCHASE_INVOICE` GL balance (`TXN 805–811`): **₹42,000.00** (`dup_purchase_gl_by_refno` count = `7`).

---

## 2. Newly Discovered Related Orphaned Stock Movements (`StockLedger 209–216`)

Read-only SQLite inspection of `ledger_stockledger` for `owner=320` (`product_id=149` *"Industrial Motor 5HP T1"*, `warehouse_id=7`) revealed matching orphaned Stock IN rows from those same `2026-11-26` test runs:

| `StockLedger.id` | Timestamp | `reference_type` | `reference_id` | `reference_line_id` | Qty IN | Backing `GoodsReceiptNote` Exists? | Status |
|---|---|---|---|---|---:|---|---|
| `209` | `2026-11-26 11:50:59` | `procurement.GoodsReceiptNote` | `6` | `8` | `6` | **NO (Deleted)** | Orphaned pre-11B Stock IN |
| `210` | `2026-11-26 11:52:58` | `procurement.GoodsReceiptNote` | `12` | `16` | `6` | **NO (Deleted)** | Orphaned pre-11B Stock IN |
| `211` | `2026-11-26 11:54:14` | `procurement.GoodsReceiptNote` | `15` | `20` | `6` | **NO (Deleted)** | Orphaned pre-11B Stock IN |
| `213` | `2026-11-26 13:30:17` | `procurement.GoodsReceiptNote` | `26` | `32` | `6` | **NO (Deleted)** | Orphaned pre-11B Stock IN |
| `214` | `2026-11-26 13:58:34` | `procurement.GoodsReceiptNote` | `30` | `37` | `6` | **NO (Deleted)** | Orphaned pre-11B Stock IN |
| `215` | `2026-11-26 14:16:53` | `procurement.GoodsReceiptNote` | `34` | `42` | `6` | **NO (Deleted)** | Orphaned pre-11B Stock IN |
| `216` | `2026-11-26 14:55:11` | `procurement.GoodsReceiptNote` | `38` | `47` | `6` | **NO (Deleted)** | Orphaned pre-11B Stock IN |
| `217` | `2026-11-27 06:09:38` | `procurement.GoodsReceiptNote` | `42` | `52` | `6` | **YES (`GRN-2026-27-00030`)** | Valid Stock IN (`Batch 25`) |

- Notice timestamps match `TXN 805–811` to the second (`11:52:58`, `11:54:14`, `13:30:17`, `13:58:34`, `14:16:53`, `14:55:11`, `06:09:38`)!
- `commerce_stock` (`id=2`, `product_id=149`, `warehouse_id=7`) holds **`quantity = 48`** (`8 × 6`, matching `StockLedger` total IN `48`), while `Product 149.stock` is **`10`** and active `ProductBatch` rows (`23, 24, 25`) total **`21`** (`10 + 5 + 6`).

---

## 3. Read-Only Reconciliation Recommendation

1. **Do NOT Delete or Modify Historical Rows (`805–810` or `209–216`):** Preserves append-only ledger immutability and baseline audit integrity.
2. **Prevent Future Occurrence in Phase 11B-2:** Enforce `pre_delete` / model-level delete rejection on any posted `PurchaseInvoice`, `ThreeWayMatch(is_posted=True)`, or `GoodsReceiptNote(is_stock_posted=True)`.
3. **Add Diagnostic Read-Only Command (`audit_procurement_gl_reconciliation`):** Surface orphaned GL vouchers (`reference_type='procurement.PurchaseInvoice'` without matching `PurchaseInvoice`) and orphaned `StockLedger` entries (`reference_type='procurement.GoodsReceiptNote'` without matching GRN) in audit reports without auto-mutating DB state.
4. **Optional Explicit Owner Adjustment (Only Upon User Sign-off Outside Migrations):** Post a compensating `JournalVoucher` (`DR PARTY_278 ₹36,000 / CR PURCHASE ₹36,000`, narration referencing `TXN 805–810`) and stock adjustment entry (`42` units out if warehouse 7 physical count confirms `6` motor units instead of `48`).
