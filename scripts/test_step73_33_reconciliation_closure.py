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
from django.urls import reverse
from bank_import.models import BankAccount, BankTransaction, BankConnection, BankAccountOpeningBalance
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry
from bank_import.brs_service import compute_comprehensive_brs

User = get_user_model()
shadab = User.objects.get(username="Shadab")
admin = User.objects.get(username="admin")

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
print("STARTING STEP 73.33 COMPREHENSIVE AUTOMATED VERIFICATION SUITE")
print("=" * 80)

# SECTION A & B: BANK ACCOUNT IDENTITY & SHA-256 CLAIMS
accounts = {a.id: a for a in BankAccount.objects.filter(connection__owner=shadab).select_related("connection", "connection__bank", "ledger_account")}
check("Section B: All 6 Bank Accounts exist for tenant Shadab", len(accounts) == 6)

ba1 = accounts.get(1)
ba4 = accounts.get(4)
ba5 = accounts.get(5)
ba6 = accounts.get(6)
ba17 = accounts.get(17)
ba18 = accounts.get(18)

check("Section B: Account #1 is HDFC with GL #173 (1010-HDFC)", ba1.connection.bank.bank_code == "HDFC" and ba1.ledger_account_id == 173)
check("Section B: Account #4 is DEMO_BANK with GL #178 (1090-DEMO_BANK-9999)", ba4.connection.bank.bank_code == "DEMO_BANK" and ba4.ledger_account_id == 178)
check("Section B: Account #5 is KOTAK with GL #174 (1020-KOTAK)", ba5.connection.bank.bank_code == "KOTAK" and ba5.ledger_account_id == 174)
check("Section B: Account #6 is IDFC with GL #175 (1090-IDFC-1088)", ba6.connection.bank.bank_code == "IDFC" and ba6.ledger_account_id == 175)
check("Section B: Account #17 is BOB with GL #176 (1090-BOB-1088)", ba17.connection.bank.bank_code == "BOB" and ba17.ledger_account_id == 176)
check("Section B: Account #18 is INDB with GL #177 (1090-INDB-9999)", ba18.connection.bank.bank_code == "INDB" and ba18.ledger_account_id == 177)

# Hash claims audit
check("Section B: Hashes are unique across accounts sharing mask *1088", ba5.account_number_hash != ba6.account_number_hash and ba5.account_number_hash != ba17.account_number_hash and ba6.account_number_hash != ba17.account_number_hash)
check("Section B: Account hashes are internal composite identifiers rather than standard 64-char hex SHA-256", len(ba5.account_number_hash) != 64 and ba5.account_number_hash.startswith("hash_"))
check("Section B: Kotak Account #5 is closed (is_active=False)", ba5.is_active == False)
check("Section B: Kotak Account #5 connection is revoked", ba5.connection.status == "revoked")

# SECTION C: KOTAK FORENSIC RECONCILIATION
brs5 = compute_comprehensive_brs(shadab, 5)
check("Section C: Kotak statement balance is 520,000.00", brs5["bank_statement_balance"] == Decimal("520000.00"))
check("Section C: Kotak Cash Book (GL #174) balance is 4,500.00 Dr", brs5["cash_book_balance"] == Decimal("4500.00"))
check("Section C: Kotak raw variance is 515,500.00", brs5["raw_variance"] == Decimal("515500.00"))
check("Section C: Kotak unmatched direct deposits is 0.00", brs5["unmatched_credits"] == Decimal("0.00"))
check("Section C: Kotak unmatched direct withdrawals is 0.00", brs5["unmatched_debits"] == Decimal("0.00"))
check("Section C: Kotak adjusted variance is 515,500.00", brs5["adjusted_variance"] == Decimal("515500.00"))
check("Section C: Kotak BRS status is PROVISIONAL — EVIDENCE REQUIRED", brs5["status_verdict"] == "PROVISIONAL — EVIDENCE REQUIRED")
check("Section C: Kotak has_approved_opening is False", brs5["has_approved_opening"] == False)

# UPI20261115992 trace
upi_txns = list(BankTransaction.objects.filter(reference_number="UPI20261115992").order_by("id"))
check("Section C: Reference UPI20261115992 exists in exactly 3 bank transactions", len(upi_txns) == 3)
check("Section C: BT #24 is on Kotak #5 and matched to Entry #1031", BankTransaction.objects.get(id=24).account_id == 5 and BankTransaction.objects.get(id=24).matched_ledger_entry_id == 1031)
check("Section C: BT #1 is on HDFC #1 and is under_review", BankTransaction.objects.get(id=1).account_id == 1 and BankTransaction.objects.get(id=1).reconciliation_status == "under_review")
check("Section C: BT #27 is on INDB #18 and is under_review", BankTransaction.objects.get(id=27).account_id == 18 and BankTransaction.objects.get(id=27).reconciliation_status == "under_review")

# SECTION D: OPENING BALANCE EVIDENCE MANAGEMENT
ob_count = BankAccountOpeningBalance.objects.count()
check("Section D: No synthetic opening balance records fabricated", ob_count == 0)

# SECTION F: CORRECTION VOUCHER #406 IMMUTABILITY
v405 = LedgerTransaction.objects.get(id=405)
check("Section F: Voucher #405 is unchanged receipt", v405.voucher_type == "receipt")
check("Section F: Line #1031 is GL #5 Dr 4,500.00", LedgerEntry.objects.get(id=1031).account_id == 5 and LedgerEntry.objects.get(id=1031).debit == Decimal("4500.00"))
check("Section F: Line #1032 is GL #4 Cr 4,500.00 (OUTPUT_GST untouched)", LedgerEntry.objects.get(id=1032).account_id == 4 and LedgerEntry.objects.get(id=1032).credit == Decimal("4500.00"))

v406 = LedgerTransaction.objects.get(id=406)
check("Section F: Correction Voucher #406 exists exactly once", LedgerTransaction.objects.filter(id=406).count() == 1)
check("Section F: Voucher #406 line #1033 is GL #174 Dr 4,500.00", LedgerEntry.objects.get(id=1033).account_id == 174 and LedgerEntry.objects.get(id=1033).debit == Decimal("4500.00"))
check("Section F: Voucher #406 line #1034 is GL #5 Cr 4,500.00", LedgerEntry.objects.get(id=1034).account_id == 5 and LedgerEntry.objects.get(id=1034).credit == Decimal("4500.00"))

# SECTION G: FINANCIAL STATEMENT INTEGRITY
e5 = LedgerEntry.objects.filter(account_id=5)
e174 = LedgerEntry.objects.filter(account_id=174)
net5 = sum(e.debit for e in e5) - sum(e.credit for e in e5)
net174 = sum(e.debit for e in e174) - sum(e.credit for e in e174)
check("Section G: GL #5 net debit balance is strictly 18,139.75", net5 == Decimal("18139.75"))
check("Section G: GL #174 net debit balance is strictly 4,500.00", net174 == Decimal("4500.00"))
check("Section G: Combined Bank Asset is strictly preserved at 22,639.75", (net5 + net174) == Decimal("22639.75"))

# Client HTTP Acceptance
c = Client()
c.force_login(shadab)

r1 = c.get("/automation/bank-import/reconcile/")
check("Section H: Bank Reconciliation Console returns 200", r1.status_code == 200)

r2 = c.get("/automation/bank-import/brs/?account_id=5")
check("Section H: Kotak BRS returns 200 and renders PROVISIONAL — EVIDENCE REQUIRED", r2.status_code == 200 and "PROVISIONAL — EVIDENCE REQUIRED" in r2.content.decode())

r3 = c.get("/automation/bank-import/opening-balances/")
check("Section H: Opening balances console returns 200", r3.status_code == 200)

r4 = c.get("/automation/bank-import/transactions/24/360/")
check("Section H: BT24 Transaction 360 returns 200 and renders Accounting Voucher Posted", r4.status_code == 200 and "Accounting Voucher Posted" in r4.content.decode())

r5 = c.get("/automation/bank-import/transactions/24/gl-correction/")
check("Section H: GL Correction preview returns 200 and shows POSTED — RECONCILIATION VERIFIED", r5.status_code == 200 and "POSTED — RECONCILIATION VERIFIED" in r5.content.decode())

r6 = c.get("/reports/erp/trial-balance/")
check("Section H: Trial Balance returns 200", r6.status_code == 200)

r7 = c.get("/reports/erp/balance-sheet/")
check("Section H: Balance Sheet returns 200", r7.status_code == 200)

r8 = c.get("/reports/bank-book/")
check("Section H: Bank Book returns 200", r8.status_code == 200)

print("=" * 80)
print(f"STEP 73.33 VERIFICATION RESULTS: {passed} PASSED, {failed} FAILED (TOTAL CHECKS: {total})")
print("=" * 80)
