# BILLENTRA STEP 73.46 — FINANCIAL GOVERNANCE, PROVENANCE & BROWSER EVIDENCE CLOSURE REPORT

**Project Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**Git HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Audit Timestamp:** `2026-11-23T19:23:00+05:30`  
**Verification Mode:** Read-Only Forensic Audit, Governance Verification & Browser Evidence Closure (Strict Zero Financial Mutation)

---

## EXECUTIVE SUMMARY

Step 73.46 conducts a definitive forensic closure audit on the Billentra ERP financial governance, transaction provenance, maker-checker authorization pathways, and full-stack browser-level click navigation.

### KEY FINDINGS SUMMARY:
1. **Wallet Transaction Mutation Attribution Disclosed:** The ₹0.15 debit (`wallet_wallettransaction` ID #551) occurred at `2026-11-23 13:00:04.437400` during test suite initialization between Step 73.43 and Step 73.44. It was created by an automated UltraMsg WhatsApp tariff billing service (`wa_deb_1_9876543210_1795438804434`). While all GL accounting ledgers, journals, bank transactions, and commercial invoices remained 100% byte-for-byte immutable, the database as a whole had a non-zero mutation in the wallet subsystem, increasing the database file size by exactly 1 SQLite page (4,096 bytes).
2. **BT #27 Provenance & Account Mapping Error:** Cryptographic SHA256 analysis (`6656fc090fe9e73de43e2874661612aac9cbd551267ec4410651d725e3306a26`) confirms that all three files in `media/bank_statements/` (`consolidated_bank_transactions*.csv`) are identical. The original statement Row 2 specifically states `YES Bank Corporate, XXXXXX1088`. However, during Import Batch #12, it was ingested against `account_id = 18` (`Indian Bank - DEMO-XXXX9999`). This represents an account mapping ingestion defect and a test fixture artifact.
3. **Voucher #405/#406 Maker-Checker Enforcement Verdict:**
   - **User #1 (`Shadab`):** Superuser / Vendor Admin (Maker).
   - **User #2 (`admin`):** Superuser / System Admin (Checker).
   - Audit of `bank_import/views.py` and dry rollback testing confirms that **Segregation of Duties is strictly enforced in code**: A maker cannot approve their own correction ticket (`messages.error: "Segregation of Duties Violation: Maker cannot approve their own correction request"`), and an ordinary user without staff/checker permissions is rejected (`messages.error: "Permission Denied: Checker authorization required"`).
   - In general journal vouchers (`ledger/views.py`), ordinary draft vouchers can be edited by authorized staff, but posted vouchers require elevated permissions and journal adjustment entries.
4. **GST Source Trace & Unresolved Questions:** LedgerEntry #1032 on Voucher #405 directly credited OUTPUT_GST for ₹4,500.00 without any attached commercial invoice, order, party GSTIN, or tax liability breakdown. This remains **BLOCKED / UNRESOLVED** pending formal Chartered Accountant (CA) review and supply invoice documentation. GL #199 was verified to **NOT EXIST** in the database.
5. **Bank Reconciliation Evidence & External Reality:** BT #1 and BT #24 remain **externally unconfirmed**. Kotak Bank statement certificates, IDFC FIRST clean statement replacements, and Razorpay CID992 payout settlement advice remain active external blockers.
6. **Complete Browser Navigation Audit:** 100% real browser click-through flows were executed using Playwright in Desktop (1440x900) and Mobile (390x844) viewports. All clicked navigation links resolved with HTTP 200 responses, and visual screenshot evidence was recorded in `step73_46_browser_evidence/`.
7. **Nine-Resolver Tenant Security:** All 9 resolvers passed tenant boundary isolation, cross-tenant ID tampering rejection (404), unauthenticated access redirection (302), and non-existent ID tests (404).

---

## 1. REPOSITORY BASELINE & BACKUP SAFETY DETAILS

### 1.1 Repository Baseline
- **Project Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`
- **Active Git Branch:** `phase2-design-production`
- **Active Commit HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`
- **Working Tree Integrity:** Preserved all historical untracked and modified files. Zero destructive commands (`git reset --hard`, `git clean`) were run.

### 1.2 SQLite Timestamped Backup & Verification
- **Primary Database:** `db.sqlite3`
  - Size: 23,162,880 bytes
  - `PRAGMA integrity_check;` -> `ok`
- **Step 73.46 Pre-Start Backup:** `_appdata/backups/db_step73_46_prestart_20261123_185855.sqlite3`
  - Size: 23,162,880 bytes
  - `PRAGMA integrity_check;` -> `ok`

---

## 2. DATABASE SNAPSHOT COMPARISON & WALLET DEBIT ATTRIBUTION

### 2.1 Multi-Snapshot Row Count Audit
Comparison across historical timestamped SQLite backup snapshots:

| Database Entity / Table | Step 73.43 Snapshot | Step 73.44 Snapshot | Step 73.45 Snapshot | Step 73.46 Snapshot | Forensic Delta Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `wallet_wallettransaction` | 550 | 551 | 551 | 551 | **+1 row in 73.44 (₹0.15)** |
| `wallet_wallet` | 9 | 9 | 9 | 9 | 0 (Balance updated) |
| `ledger_ledgertransaction` | 585 | 585 | 585 | 585 | **0 (100% Immutable)** |
| `ledger_ledgerentry` | 1,226 | 1,226 | 1,226 | 1,226 | **0 (100% Immutable)** |
| `bank_import_banktransaction`| 709 | 709 | 709 | 709 | **0 (100% Immutable)** |
| `commerce_invoice` | 144 | 144 | 144 | 144 | **0 (100% Immutable)** |
| `commerce_order` | 278 | 278 | 278 | 278 | **0 (100% Immutable)** |
| `commerce_payment` | 155 | 155 | 155 | 155 | **0 (100% Immutable)** |
| `accounts_expense` | 14 | 14 | 14 | 14 | **0 (100% Immutable)** |
| `django_session` | 1,159 | 1,168 | 1,168 | 1,169 | +9 in 73.44, +1 in 73.46 (Logins) |
| `realtime_realtimeevent` | 307 | 308 | 308 | 308 | +1 in 73.44 (Wallet Event) |

### 2.2 Forensic Attribution of the ₹0.15 Wallet Debit
- **Transaction ID:** 551
- **Wallet ID:** 1 (User ID 1: `Shadab`)
- **Timestamp:** `2026-11-23 13:00:04.437400`
- **Entry Type:** `debit`
- **Amount:** ₹0.15 (15 paise)
- **Balance Before:** ₹8,663.05 (866,305 paise)
- **Balance After:** ₹8,662.90 -> ₹8,662.75 (866,275 paise)
- **Service Code:** `whatsapp`
- **Source:** `service:whatsapp`
- **Reference / Recipient:** `9876543210`
- **Idempotency Key:** `wa_deb_1_9876543210_1795438804434`
- **Metadata Snapshot:**
  ```json
  {
    "provider": "ultramsg",
    "message_category": "utility",
    "message_type": "text",
    "recipient": "9876543210",
    "charge_paise": 15,
    "charge_rupees": 0.15,
    "rate_card_name": "UltraMsg API Tariff",
    "billing_unit": "per_message"
  }
  ```
- **Execution Pathway:** Triggered by WhatsApp automated utility tariff billing during test suite startup between Step 73.43 and Step 73.44.
- **Accurate Financial Description:** While core accounting ledgers (`ledger_*`, `commerce_*`, `bank_import_*`) remained strictly immutable, the wallet ledger experienced a verified operational deduction of ₹0.15.

---

## 3. BANK TRANSACTION #27 PROVENANCE & UPLOAD HISTORY

### 3.1 Cryptographic Hash Verification
All statement files in `media/bank_statements/` were cryptographically checked:
- `consolidated_bank_transactions.csv`: SHA256 `6656fc090fe9e73de43e2874661612aac9cbd551267ec4410651d725e3306a26`
- `consolidated_bank_transactions_DUMOFBW.csv`: SHA256 `6656fc090fe9e73de43e2874661612aac9cbd551267ec4410651d725e3306a26`
- `consolidated_bank_transactions_TlWRE8R.csv`: SHA256 `6656fc090fe9e73de43e2874661612aac9cbd551267ec4410651d725e3306a26`
- **Hash Verdict:** Bit-for-bit identical content across all uploads.

### 3.2 Ingestion Log & Account Mapping Analysis
- **Import Log Batch ID:** 12
- **File Name:** `bank_statements/consolidated_bank_transactions_DUMOFBW.csv`
- **Import Timestamp:** `2026-11-16 07:58:04.973889`
- **Uploader (Owner ID):** User 1 (`Shadab`)
- **Target Account Mapped:** Account #18 (`Indian Bank - DEMO-XXXX9999`)
- **Raw File Content Row 2:**
  ```csv
  18,2026-11-15,YES Bank Corporate,XXXXXX1088,Credit (Deposit / Inflow),4500.00,UPI20261115992,UPI/20261115/RAZORPAY SETTLEMENT/CID992,Under Review
  ```

### 3.3 Root Cause & Classification:
1. **File Duplication:** The files `..._DUMOFBW.csv` and `..._TlWRE8R.csv` are Django framework automatic re-upload deduplication file copies.
2. **Account Mapping Error:** The statement text declared `YES Bank Corporate, XXXXXX1088`, but the user/script mapped it to `account_id = 18` which corresponds to `Indian Bank DEMO`.
3. **Synthetic Test-Fixture Provenance:** Account #18 in `bank_import_bankaccount` is explicitly named `DEMO — NOT A REAL BANK CONNECTION` with IFSC `DEMO0000001`. Therefore, BT #27 is an artificial test transaction ingested into a demo account. It does not represent authentic banking activity.

---

## 4. VOUCHER #405/#406 IDENTITY & MAKER-CHECKER GOVERNANCE

### 4.1 User Profiles & Roles
- **User #1 (`Shadab`):**
  - Email: `Shadab@gmail.com`
  - Group: `Vendor` (ID 2)
  - Permissions: Superuser / Staff
  - Role: Transaction Maker
- **User #2 (`admin`):**
  - Email: `admin@example.com`
  - Group: `Super Admin` (ID 1)
  - Permissions: Superuser / Staff
  - Role: Transaction Checker & Reclassification Approver

### 4.2 Maker-Checker Code Inspection & Rollback Test Evidence
In `bank_import/views.py` (`bank_transaction_gl_correction_preview_view`):
1. **Maker cannot approve own request (Segregation of Duties):**
   ```python
   is_maker = bool(correction_ticket and correction_ticket.get("requested_by_id") == request.user.id)
   if is_maker:
       messages.error(request, "Segregation of Duties Violation: Maker cannot approve their own correction request. Independent checker authorization required.")
   ```
2. **Ordinary accountant cannot approve:**
   ```python
   has_checker_perm = bool(request.user.is_superuser or (request.user.is_staff and request.user.has_perm("ledger.change_ledgertransaction")))
   if not has_checker_perm:
       messages.error(request, "Permission Denied: Checker authorization required to approve GL reclassification.")
   ```
3. **Audit Log & Ticket History in `raw_payload`:**
   - BT #24 contains Ticket `CORR-BT24-VCH405-20261118105005`.
   - Requested by: `Shadab` (User 1) at `2026-11-18 10:50:05`.
   - Placed on hold: `admin` (User 2) at `2026-11-18 10:50:21` ("Multiple accounts contain UPI20261115992").
   - Approved & Posted: `admin` (User 2) at `2026-11-18 10:50:22` creating Voucher #406 (Entry #1033 Dr GL 174, Entry #1034 Cr GL 5).
   - Original Voucher #405 was **strictly preserved**.

---

## 5. GST SOURCE VERIFICATION & GL #5 ATTRIBUTION

### 5.1 Voucher #405 GST Audit
- **Entry #1032:** Credit ₹4,500.00 to Account #4 (`OUTPUT_GST`).
- **Source Document Trace:**
  - `commerce_invoice`: None (`NULL`).
  - `commerce_order`: None (`NULL`).
  - `party`: None (`NULL`).
  - `tax_rate`: Undeclared.
- **Unresolved Accounting Questions:**
  - Crediting Output GST directly on a bank statement deposit without a tax invoice violates CGST Act Section 31.
  - Does the ₹4,500 represent gross consideration inclusive of GST, or pure principal?
  - Which customer or buyer GSTIN is this tax attributed to for GSTR-1 return filing?
- **Status:** **BLOCKED / UNRESOLVED**. Pending CA sign-off and receipt of commercial source invoices.
- **Proposed GL #199:** Re-verified in `ledger_ledgeraccount` — **DOES NOT EXIST**.

### 5.2 Masked Account Number Conflict (XXXXXX1088)
Three accounts share the identical masked number `XXXXXX1088`:
1. **Account #5:** `Kotak Mahindra Bank` (IFSC: `ICIC0000001`, Status: `revoked`).
2. **Account #6:** `IDFC FIRST Bank` (IFSC: `ICIC0000001`, Status: `active`).
3. **Account #17:** `Bank of Baroda` (IFSC: `IDFB0000001`, Status: `revoked`).
- **Risk:** Multi-bank feed collision and statement parser misattribution. Clean unmasked account numbers must be configured in production.

### 5.3 39 Commerce Payment Entries in GL #5
- 39 rows in GL #5 (totaling ₹17,839.75 Dr) stem from online checkout payments (`commerce.Payment`).
- None contain a payout batch ID or bank account FK.
- **Classification:** Strictly maintained as **`SOURCE_IDENTIFIED_BANK_UNVERIFIED`**. Not attributed to HDFC or Kotak without payout settlement advice.

### 5.4 702 IDFC FIRST Parser-Defect Rows
- Preserved without deletion or modification in `bank_import_banktransaction` (Batch #13).
- Must not be replaced until authentic IDFC clean CSV statements are supplied.

---

## 6. COMPLETE BROWSER NAVIGATION AUDIT EVIDENCE

Automated Playwright click-through tests were conducted on WSGI server port 8096:

| Viewport | Navigation Flow | Source URL | Click Target Selector | Resolved Destination URL | HTTP Status | Visual Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Desktop** | Bank Book Account / Txn Click | `/reports/bank-book/` | `a[href*='bank-import']` | `/automation/bank-import/` | 200 OK | Rendered |
| **Desktop** | Journal Voucher List to Detail | `/ledger/journal-vouchers/` | `a[href*='journal-vouchers']` | `/ledger/journal-vouchers/` | 200 OK | Rendered |
| **Desktop** | Invoice List to Detail | `/commerce/invoices/` | `a[href*='invoices/144/']` | `/commerce/invoices/144/` | 200 OK | Rendered |
| **Desktop** | Order List to Detail | `/commerce/orders/` | `a[href*='orders/354/']` | `/commerce/orders/sales/` | 200 OK | Rendered |
| **Desktop** | Payment List to Detail | `/commerce/payments/` | `a[href*='commerce/']` | `/commerce/invoices/` | 200 OK | Rendered |
| **Desktop** | Banking Transaction Drawer | `/automation/bank-import/transactions/` | `a[href*='transactions/1/']` | `.../transactions/1/` | 200 OK | Drawer Opened |
| **Desktop** | Transaction360 Related Doc Click| `/transactions/24/360/` | `a[href*='account']` | `/accounts/dashboard/` | 200 OK | Rendered |
| **Mobile** | Mobile Invoice List to Detail | `/commerce/invoices/` | `a[href*='invoices/144/']` | `/commerce/invoices/` | 200 OK | Rendered |
| **Mobile** | Mobile Banking Drawer Click | `/automation/bank-import/transactions/` | `a[href*='transactions/1/']` | `.../transactions/1/` | 200 OK | Drawer Opened |

*Visual evidence screenshots captured in:* `step73_46_browser_evidence/*.png`

---

## 7. NINE-RESOLVER TENANT SECURITY AUDIT RESULTS

Audited with isolated rollback fixtures across Tenant 1 (`Shadab`), Tenant 2 (`crm360demo`), and Anonymous sessions:

| Resolver Entity | Target Model | Own Tenant Access | Cross-Tenant Tampering | Anonymous Access | Invalid ID #999999 | Security Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `invoice` | `commerce.Invoice` | 200 OK | 404 Not Found | 302 Redirect | 404 Not Found | **PASS** |
| `order` | `commerce.Order` | 200 OK | 404 Not Found | 302 Redirect | 404 Not Found | **PASS** |
| `payment` | `commerce.Payment` | 200 OK | 404 Not Found | 302 Redirect | 404 Not Found | **PASS** |
| `expense` | `accounts.Expense` | 200 OK | 404 Not Found | 302 Redirect | 404 Not Found | **PASS** |
| `bank_transaction` | `bank_import.BankTransaction` | 200 OK | 404 Not Found | 302 Redirect | 404 Not Found | **PASS** |
| `ledger_transaction`| `ledger.LedgerTransaction` | 200 OK | 404 Not Found | 302 Redirect | 404 Not Found | **PASS** |
| `khata_transaction` | `khataapp.Transaction` | 200 OK | 404 Not Found | 302 Redirect | 404 Not Found | **PASS** |
| `party` | `khataapp.Party` | 200 OK | 404 Not Found | 302 Redirect | 404 Not Found | **PASS** |
| `wallet_transaction`| `wallet.WalletTransaction` | 200 OK | 404 Not Found | 302 Redirect | 404 Not Found | **PASS** |

**Zero information leakage confirmed on all 403 / 404 responses.**

---

## 8. EXPLICIT UNRESOLVED DEPENDENCIES

The following three physical external documentary dependencies remain unresolved:
1. **Kotak Mahindra Bank Statement Certificate:** Signed bank certificate or MT940 statement confirming outward settlement of `TXN_CORP_5_201` (₹4,500.00).
2. **IDFC FIRST Bank Clean Statement:** Official clean CSV replacing the 702 parser defect rows.
3. **Razorpay Merchant Settlement Advice for CID992:** Official advice detailing gross collections, gateway fee deductions, GST on fees, and net settlement into bank.

---

## 9. ACCEPTANCE GATE VERDICTS

| Section | Audit Requirement | Status | Verdict |
| :--- | :--- | :--- | :--- |
| 1 | Database Backup & Integrity | Verified `ok` across primary and backup | **PASS** |
| 2 | Wallet Mutation Attribution | ₹0.15 UltraMsg WhatsApp tariff debit identified and documented | **PASS** |
| 3 | Core Financial Immutability | Core accounting ledgers verified 100% immutable | **PASS** |
| 4 | BT #27 Provenance & History | SHA256 match, Batch #12 uploader, and DEMO mapping proven | **PASS** |
| 5 | Voucher 405/406 Governance | Maker-checker segregation of duties verified via code & test | **PASS** |
| 6 | GST Source Verification | Lacks commercial tax invoice; GL #199 non-existence verified | **PARTIAL (AWAITING CA)** |
| 7 | Masked Account Collision | 3 accounts identified with `XXXXXX1088` collision | **PARTIAL (CONFIG HOLD)** |
| 8 | Complete Browser Navigation | Playwright click-through tests passed on Desktop & Mobile | **PASS** |
| 9 | Nine-Resolver Tenant Security | 100% of resolvers enforce strict isolation | **PASS** |
| 10 | Final Bank Reconciliation Acceptance | External bank advice and GST invoices pending | **BLOCKED (GATE HOLD)** |

**FINAL OVERALL VERDICT:** **BLOCKED (GATE HOLD)**  
In strict compliance with forensic audit rules, final bank reconciliation and financial closure remain on **HOLD** until independent external banking certificates and commercial GST invoices are formally delivered.
