# FINANCIAL & INVENTORY INVARIANTS — FINAL SECURITY CHECK

**Project:** JaisTech ERP / Billentra  
**Primary Database:** `db.sqlite3` (Read-Only URI Inspection: `mode=ro`)  
**SQLite Integrity Check:** `PRAGMA integrity_check;` → **`[('ok',)]`**  

---

## 1. Legacy Ownerless Party Preservation (Task 5)

Read-only inspection of `khataapp_party` and all linked tables confirms zero mutations occurred:

| Party ID | Name | `owner_id` | Transactions | Orders | Quotations | LedgerAccounts | LedgerEntry `(count, debit, credit)` | Status |
| :---: | :--- | :---: | :--- | :--- | :--- | :--- | :--- | :---: |
| **2** | `Rahul Verma (Demo)` | `None` | `[(1, 'credit', 36000, 0)]` | `[(1, 'SALE', owner=5, due=0, qty=12)]` | `[(1, 'QUO-DEMO-001', by=5, total=36000)]` | `[(32, 'Rahul Verma (Demo)', owner=5)]` | `(13, 36000, 560)` | **UNCHANGED** |
| **23** | `Step7 Customer No Owner` | `None` | `[]` | `[]` | `[]` | `[]` | `(0, 0, 0)` | **UNCHANGED** |
| **91** | `Acme Alpha Customer` | `None` | `[]` | `[]` | `[]` | `[]` | `(0, 0, 0)` | **UNCHANGED** |
| **92** | `Rival Beta Customer` | `None` | `[]` | `[]` | `[]` | `[]` | `(0, 0, 0)` | **UNCHANGED** |
| **93** | `Apex Premier Client` | `None` | `[]` | `[]` | `[]` | `[]` | `(0, 0, 0)` | **UNCHANGED** |

No ownership assignment or backfill was performed.

---

## 2. Entity Counts & Baseline Comparison (Task 6)

Compared against pre-remediation baseline in `ENTITY_ID_COVERAGE_MATRIX.md`:

| Invariant / Entity | Baseline Count | Current Primary DB Count | Delta | Status |
| :--- | :---: | :---: | :---: | :---: |
| `khataapp.Party` | 246 | **246** | `0` | **VERIFIED** |
| `khataapp.Transaction` | 8 | **8** | `0` | **VERIFIED** |
| `commerce.Order` (Total) | 382 | **382** | `0` | **VERIFIED** |
| `commerce.Order` (`PURCHASE`) | *No separate split in baseline* | **222** | — | **RECORDED** (`222 + 160 = 382`) |
| `commerce.Order` (`SALE`) | *No separate split in baseline* | **160** | — | **RECORDED** |
| `commerce.OrderItem` | 395 | **395** | `0` | **VERIFIED** |
| `commerce.Quotation` | 3 | **3** | `0` | **VERIFIED** |
| `commerce.Invoice` | 149 | **149** | `0` | **VERIFIED** |
| `commerce.Payment` | 155 | **155** | `0` | **VERIFIED** |
| `commerce.Product` | 134 | **134** | `0` | **VERIFIED** |
| `commerce.Warehouse` | 30 | **30** | `0` | **VERIFIED** |
| `commerce.Stock` (Warehouse stock rows) | 22 | **22** | `0` | **VERIFIED** |
| `ledger.StockLedger` | 185 | **185** | `0` | **VERIFIED** |
| `ledger.LedgerAccount` | 238 | **238** | `0` | **VERIFIED** |
| `ledger.LedgerEntry` | *Not listed in baseline matrix* | **1240** | — | **RECORDED** (balanced) |
| `ledger.JournalVoucher` | 1 | **1** | `0` | **VERIFIED** |
| `ledger.JournalVoucherLine` | 0 | **0** | `0` | **VERIFIED** |
| `procurement.GoodsReceiptNote` | 23 | **23** | `0` | **VERIFIED** |
| `procurement.GoodsReceiptItem` | 42 | **42** | `0` | **VERIFIED** |
| `procurement.ProductBatch` | 34 | **34** | `0` | **VERIFIED** |
| `procurement.PurchaseRequisition` | 105 | **105** | `0` | **VERIFIED** |
| `procurement.PurchaseRequisitionItem` | 127 | **127** | `0` | **VERIFIED** |
| `procurement.SupplierProduct` | 9 | **9** | `0` | **VERIFIED** |

---

## 3. Financial & Inventory Balance Verification

| Balance Metric | Observed Value | Baseline Availability / Note | Status |
| :--- | :--- | :--- | :--- |
| `ledger.LedgerEntry` Total Debit vs Total Credit | `Debit = 3397497.72`, `Credit = 3397497.72` | Balanced (`Debit == Credit`, `0.00` variance) | **VERIFIED BALANCED** |
| `commerce.Product` total `stock` sum | `1597` | No prior numeric total in `ENTITY_ID_COVERAGE_MATRIX.md` | **NOT VERIFIED AGAINST BASELINE** (current snapshot recorded) |
| `commerce.Stock` warehouse `quantity` sum | `1233` | No prior numeric total in `ENTITY_ID_COVERAGE_MATRIX.md` | **NOT VERIFIED AGAINST BASELINE** (current snapshot recorded) |
| `ledger.StockLedger` `(qty_in, qty_out)` sum | `(1118, 218)` | No prior numeric total in `ENTITY_ID_COVERAGE_MATRIX.md` | **NOT VERIFIED AGAINST BASELINE** (current snapshot recorded) |
| `procurement.ProductBatch` `available_quantity` sum | `1091` | No prior numeric total in `ENTITY_ID_COVERAGE_MATRIX.md` | **NOT VERIFIED AGAINST BASELINE** (current snapshot recorded) |
| `commerce.Invoice` total amount sum | `89130.36` | No prior numeric total in `ENTITY_ID_COVERAGE_MATRIX.md` | **NOT VERIFIED AGAINST BASELINE** (current snapshot recorded) |
| `commerce.Payment` active amount sum | `79057.36` | No prior numeric total in `ENTITY_ID_COVERAGE_MATRIX.md` | **NOT VERIFIED AGAINST BASELINE** (current snapshot recorded) |
| `khataapp.Transaction` active `(credit, debit)` sum | `(51300, 1150)` | No prior numeric total in `ENTITY_ID_COVERAGE_MATRIX.md` | **NOT VERIFIED AGAINST BASELINE** (current snapshot recorded) |
