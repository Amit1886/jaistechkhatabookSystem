import os
import sys
from decimal import Decimal

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from bank_import.models import BankAccount, BankTransaction, BankAccountOpeningBalance, BankImportLog
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry
from commerce.models import Invoice, Payment
from bank_import.brs_service import compute_comprehensive_brs

User = get_user_model()
shadab = User.objects.get(username="Shadab")

passed = 0
failed = 0
total = 0

def check(name, cond):
    global passed, failed, total
    total += 1
    if cond:
        passed += 1
        print(f"[PASS] {total:03d}. {name}")
    else:
        failed += 1
        print(f"[FAIL] {total:03d}. {name}")

print("=" * 80)
print("STARTING STEP 73.34 EVIDENCE-BACKED RECONCILIATION & INTEGRITY TEST SUITE")
print("=" * 80)

# 1. SECTION 1: SAFETY & BASELINE
check("Section 1: BankAccount count strictly 6", BankAccount.objects.count() == 6)
check("Section 1: BankTransaction count strictly 709", BankTransaction.objects.count() == 709)
check("Section 1: Invoices count strictly 144", Invoice.objects.count() == 144)
check("Section 1: Payments count strictly 155", Payment.objects.count() == 155)

# 2. SECTION 2: KOTAK #5 DOCUMENTARY OPENING BALANCE AUDIT
ba5 = BankAccount.objects.get(id=5)
check("Section 2: Kotak #5 connection status is revoked", ba5.connection.status == "revoked")
check("Section 2: Kotak #5 active status is False", ba5.is_active == False)
check("Section 2: Kotak #5 opening balance records count is 0 (no synthetic data)", BankAccountOpeningBalance.objects.filter(account=ba5).count() == 0)
check("Section 2: Kotak #5 opening_balance field is 0.00", ba5.opening_balance == Decimal("0.00"))

brs5 = compute_comprehensive_brs(shadab, 5)
check("Section 2: Kotak statement balance is 520,000.00", brs5["bank_statement_balance"] == Decimal("520000.00"))
check("Section 2: Kotak Cash Book (GL #174) is 4,500.00 Dr", brs5["cash_book_balance"] == Decimal("4500.00"))
check("Section 2: Kotak raw variance is 515,500.00", brs5["raw_variance"] == Decimal("515500.00"))
check("Section 2: Kotak adjusted variance is 515,500.00", brs5["adjusted_variance"] == Decimal("515500.00"))
check("Section 2: Kotak status strictly remains PROVISIONAL — EVIDENCE REQUIRED", brs5["status_verdict"] == "PROVISIONAL — EVIDENCE REQUIRED")

# 3. SECTION 3: UPI20261115992 THREE-ACCOUNT INVESTIGATION
bt1 = BankTransaction.objects.get(id=1)
bt24 = BankTransaction.objects.get(id=24)
bt27 = BankTransaction.objects.get(id=27)

check("Section 3: BT #24 is on Kotak #5 and matched to Entry #1031", bt24.account_id == 5 and bt24.matched_ledger_entry_id == 1031 and bt24.reconciliation_status == "matched")
check("Section 3: BT #1 is on HDFC #1 and is under_review", bt1.account_id == 1 and bt1.matched_ledger_entry_id is None and bt1.reconciliation_status == "under_review")
check("Section 3: BT #27 is on INDB #18 and is under_review", bt27.account_id == 18 and bt27.matched_ledger_entry_id is None and bt27.reconciliation_status == "under_review")
check("Section 3: BT #24 provider ID is TXN_CORP_5_201", bt24.raw_payload.get("provider_transaction_id") == "TXN_CORP_5_201")
check("Section 3: BT #1 provider ID is TXN_CORP_1_201", bt1.raw_payload.get("provider_transaction_id") == "TXN_CORP_1_201")
check("Section 3: BT #27 import batch is 12 (consolidated_bank_transactions_DUMOFBW.csv)", bt27.raw_payload.get("import_batch_id") == 12)

# 4. SECTION 4: HDFC #1 UNMATCHED ₹4,500 CREDIT & CUSTOMER AUDIT
inv_4500 = Invoice.objects.filter(amount=4500).count()
pay_4500 = Payment.objects.filter(amount=4500).count()
check("Section 4: No customer invoices exist for ₹4,500", inv_4500 == 0)
check("Section 4: No customer payments exist for ₹4,500", pay_4500 == 0)
check("Section 4: BT #1 remains under_review without fake customer match", bt1.reconciliation_status == "under_review" and bt1.matched_invoice_id is None)

# 5. SECTION 5: MULTI-ACCOUNT EXCEPTION RESOLUTION & BRS STATUSES
check("Section 5: HDFC Account #1 has unmatched bank charge Txn #23 of ₹150", BankTransaction.objects.filter(account_id=1, id=23, amount=150, transaction_type="debit").exists())
check("Section 5: IDFC Account #6 has 702 unreconciled statement transactions", BankTransaction.objects.filter(account_id=6, reconciliation_status="unreconciled").count() == 702)

# 6. SECTION 6: VOUCHER #405, #406 & LEDGER INTEGRITY
v405 = LedgerTransaction.objects.get(id=405)
e1031 = LedgerEntry.objects.get(id=1031)
e1032 = LedgerEntry.objects.get(id=1032)
check("Section 6: Voucher #405 is receipt referencing BankTransaction #24", v405.voucher_type == "receipt" and v405.reference_id == 24)
check("Section 6: Entry #1031 strictly GL #5 Dr 4,500.00", e1031.account_id == 5 and e1031.debit == Decimal("4500.00"))
check("Section 6: Entry #1032 strictly GL #4 Output GST Cr 4,500.00", e1032.account_id == 4 and e1032.credit == Decimal("4500.00"))

v406 = LedgerTransaction.objects.get(id=406)
e1033 = LedgerEntry.objects.get(id=1033)
e1034 = LedgerEntry.objects.get(id=1034)
check("Section 6: Correction Voucher #406 is journal referencing BankTransactionCorrection #24", v406.voucher_type == "journal" and v406.reference_id == 24)
check("Section 6: Entry #1033 strictly GL #174 Dr 4,500.00", e1033.account_id == 174 and e1033.debit == Decimal("4500.00"))
check("Section 6: Entry #1034 strictly GL #5 Cr 4,500.00", e1034.account_id == 5 and e1034.credit == Decimal("4500.00"))

gl5_entries = LedgerEntry.objects.filter(account_id=5)
gl174_entries = LedgerEntry.objects.filter(account_id=174)
net5 = sum(e.debit for e in gl5_entries) - sum(e.credit for e in gl5_entries)
net174 = sum(e.debit for e in gl174_entries) - sum(e.credit for e in gl174_entries)
check("Section 6: GL #5 net debit is strictly 18,139.75", net5 == Decimal("18139.75"))
check("Section 6: GL #174 net debit is strictly 4,500.00", net174 == Decimal("4500.00"))
check("Section 6: Combined Bank Asset strictly preserved at 22,639.75", (net5 + net174) == Decimal("22639.75"))

# 7. SECTION 7: HTTP VIEWS HEALTH
c = Client()
c.force_login(shadab)

r_rec = c.get("/automation/bank-import/reconcile/")
check("Section 7: Bank Reconciliation Workspace returns 200", r_rec.status_code == 200)

r_brs = c.get("/automation/bank-import/brs/?account_id=5")
check("Section 7: Kotak BRS returns 200 and displays PROVISIONAL — EVIDENCE REQUIRED", r_brs.status_code == 200 and "PROVISIONAL — EVIDENCE REQUIRED" in r_brs.content.decode())

r_op = c.get("/automation/bank-import/opening-balances/")
check("Section 7: Opening Balances Console returns 200", r_op.status_code == 200)

r_360 = c.get("/automation/bank-import/transactions/24/360/")
check("Section 7: BT24 Transaction 360 returns 200 and shows Accounting Voucher Posted", r_360.status_code == 200 and "Accounting Voucher Posted" in r_360.content.decode())

r_tb = c.get("/reports/erp/trial-balance/")
check("Section 7: Trial Balance returns 200", r_tb.status_code == 200)

r_bs = c.get("/reports/erp/balance-sheet/")
check("Section 7: Balance Sheet returns 200", r_bs.status_code == 200)

print("=" * 80)
print(f"STEP 73.34 VERIFICATION RESULTS: {passed} PASSED, {failed} FAILED (TOTAL CHECKS: {total})")
print("=" * 80)
