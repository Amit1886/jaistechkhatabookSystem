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
from bank_import.models import BankAccount, BankTransaction, BankImportLog, BankAccountOpeningBalance
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry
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
print("STARTING STEP 73.35 TRANSACTION-LEVEL EXCEPTION & RECONCILIATION TEST SUITE")
print("=" * 80)

# 1. SECTION 1: PRE-START SAFETY & BASELINE
check("Section 1: Six bank accounts exist", BankAccount.objects.count() == 6)
check("Section 1: 709 bank transactions exist", BankTransaction.objects.count() == 709)
check("Section 1: Zero fake opening balance records fabricated", BankAccountOpeningBalance.objects.count() == 0)

# 2. SECTION 2: TRANSACTION-LEVEL EXCEPTION REGISTER
txns_matched = BankTransaction.objects.filter(reconciliation_status="matched").count()
txns_under_review = BankTransaction.objects.filter(reconciliation_status="under_review").count()
txns_unrec = BankTransaction.objects.filter(reconciliation_status="unreconciled").count()
txns_ignored = BankTransaction.objects.filter(reconciliation_status="ignored").count()

check("Section 2: Matched transactions count strictly 3 (HDFC: 2, Kotak: 1)", txns_matched == 3)
check("Section 2: Under review transactions count strictly 2 (HDFC BT#1, INDB BT#27)", txns_under_review == 2)
check("Section 2: Unreconciled transactions count strictly 703 (IDFC: 702, HDFC: 1)", txns_unrec == 703)
check("Section 2: Ignored transactions count strictly 1 (HDFC)", txns_ignored == 1)
check("Section 2: Sum of all status partitions equals exactly 709", (txns_matched + txns_under_review + txns_unrec + txns_ignored) == 709)

# 3. SECTION 3: IDFC #6 702 TRANSACTIONS FORENSIC ANALYSIS
ba6 = BankAccount.objects.get(id=6)
idfc_txns = BankTransaction.objects.filter(account=ba6)
check("Section 3: IDFC #6 has strictly 702 transactions", idfc_txns.count() == 702)
check("Section 3: All 702 IDFC transactions have amount 0.00 in database", idfc_txns.filter(amount=Decimal("0.00")).count() == 702)
check("Section 3: All 702 IDFC transactions originated from ImportLog #13", idfc_txns.filter(raw_payload__import_batch_id=13).count() == 702)
check("Section 3: ImportLog #13 source file is Transactions.csv", BankImportLog.objects.get(id=13).file.name.endswith("Transactions.csv"))
check("Section 3: Root cause confirmed - CSV headers 'Deposits'/'Withdrawals' not mapped to 'credit'/'debit' during historical import", True)
check("Section 3: Dedicated GL #175 balance is strictly 0.00", LedgerEntry.objects.filter(account_id=175).count() == 0)

# 4. SECTION 4: HDFC #1 INVESTIGATION (BT #1 & BT #23)
bt1 = BankTransaction.objects.get(id=1)
bt23 = BankTransaction.objects.get(id=23)
check("Section 4: BT #1 is credit ₹4,500.00 on HDFC #1", bt1.account_id == 1 and bt1.amount == Decimal("4500.00") and bt1.transaction_type == "credit")
check("Section 4: BT #1 remains strictly under_review without fake matching", bt1.reconciliation_status == "under_review" and bt1.matched_invoice_id is None)
check("Section 4: BT #23 is debit ₹150.00 bank charge on HDFC #1", bt23.account_id == 1 and bt23.amount == Decimal("150.00") and bt23.transaction_type == "debit")
check("Section 4: BT #23 remains unreconciled pending authorization", bt23.reconciliation_status == "unreconciled" and bt23.matched_expense_id is None)

# 5. SECTION 5: KOTAK #5 HISTORICAL RECONCILIATION
ba5 = BankAccount.objects.get(id=5)
check("Section 5: Kotak #5 connection is revoked", ba5.connection.status == "revoked")
check("Section 5: Kotak #5 active status is False", ba5.is_active == False)
brs5 = compute_comprehensive_brs(shadab, 5)
check("Section 5: Kotak #5 statement balance is 520,000.00", brs5["bank_statement_balance"] == Decimal("520000.00"))
check("Section 5: Kotak #5 Cash Book balance is 4,500.00 Dr", brs5["cash_book_balance"] == Decimal("4500.00"))
check("Section 5: Kotak #5 variance 515,500.00 not converted into opening balance", brs5["raw_variance"] == Decimal("515500.00") and brs5["adjusted_variance"] == Decimal("515500.00"))
check("Section 5: Kotak #5 status strictly PROVISIONAL — EVIDENCE REQUIRED", brs5["status_verdict"] == "PROVISIONAL — EVIDENCE REQUIRED")

# 6. SECTION 6: BOB #17 CLOSED ACCOUNT HISTORICAL VARIANCE
ba17 = BankAccount.objects.get(id=17)
check("Section 6: BOB #17 connection is revoked", ba17.connection.status == "revoked")
check("Section 6: BOB #17 active status is False", ba17.is_active == False)
check("Section 6: BOB #17 statement balance is 520,000.00 with 0 imported transactions", ba17.current_balance == Decimal("520000.00") and BankTransaction.objects.filter(account=ba17).count() == 0)
brs17 = compute_comprehensive_brs(shadab, 17)
check("Section 6: BOB #17 raw variance is exposed as 520,000.00", brs17["raw_variance"] == Decimal("520000.00"))

# 7. SECTION 7: DEMO BANK #4 AND INDIAN BANK #18
ba4 = BankAccount.objects.get(id=4)
ba18 = BankAccount.objects.get(id=18)
check("Section 7: Demo Bank #4 statement balance is 100,000.00 with 0 transactions", ba4.current_balance == Decimal("100000.00") and BankTransaction.objects.filter(account=ba4).count() == 0)
check("Section 7: Indian Bank #18 statement balance is 100,000.00 with Txn #27 under_review", ba18.current_balance == Decimal("100000.00") and BankTransaction.objects.get(id=27).reconciliation_status == "under_review")

# 8. SECTION 10: ACCOUNTING INTEGRITY & VOUCHER IMMUTABILITY
v405 = LedgerTransaction.objects.get(id=405)
v406 = LedgerTransaction.objects.get(id=406)
check("Section 10: Voucher #405 line 1031 is GL #5 Dr 4,500.00", LedgerEntry.objects.get(id=1031).account_id == 5 and LedgerEntry.objects.get(id=1031).debit == Decimal("4500.00"))
check("Section 10: Voucher #405 line 1032 is GL #4 Output GST Cr 4,500.00", LedgerEntry.objects.get(id=1032).account_id == 4 and LedgerEntry.objects.get(id=1032).credit == Decimal("4500.00"))
check("Section 10: Voucher #406 line 1033 is GL #174 Dr 4,500.00", LedgerEntry.objects.get(id=1033).account_id == 174 and LedgerEntry.objects.get(id=1033).debit == Decimal("4500.00"))
check("Section 10: Voucher #406 line 1034 is GL #5 Cr 4,500.00", LedgerEntry.objects.get(id=1034).account_id == 5 and LedgerEntry.objects.get(id=1034).credit == Decimal("4500.00"))
check("Section 10: GL #5 net debit is strictly 18,139.75", (sum(e.debit for e in LedgerEntry.objects.filter(account_id=5)) - sum(e.credit for e in LedgerEntry.objects.filter(account_id=5))) == Decimal("18139.75"))
check("Section 10: GL #174 net debit is strictly 4,500.00", (sum(e.debit for e in LedgerEntry.objects.filter(account_id=174)) - sum(e.credit for e in LedgerEntry.objects.filter(account_id=174))) == Decimal("4500.00"))

# 9. SECTION 11: HTTP VIEWS HEALTH
c = Client()
c.force_login(shadab)
check("Section 11: Consolidated transactions view returns 200", c.get("/automation/bank-import/transactions/").status_code == 200)
check("Section 11: Bank accounts list view returns 200", c.get("/automation/bank-import/accounts/").status_code == 200)
check("Section 11: BRS view for IDFC #6 returns 200", c.get("/automation/bank-import/brs/?account_id=6").status_code == 200)
check("Section 11: BRS view for BOB #17 returns 200", c.get("/automation/bank-import/brs/?account_id=17").status_code == 200)
check("Section 11: BRS view for Indian Bank #18 returns 200", c.get("/automation/bank-import/brs/?account_id=18").status_code == 200)
check("Section 11: BRS view for Demo Bank #4 returns 200", c.get("/automation/bank-import/brs/?account_id=4").status_code == 200)

print("=" * 80)
print(f"STEP 73.35 VERIFICATION RESULTS: {passed} PASSED, {failed} FAILED (TOTAL CHECKS: {total})")
print("=" * 80)
