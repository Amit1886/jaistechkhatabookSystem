import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.db.models import Sum
from accounts.models import User
from ledger.models import LedgerEntry, LedgerAccount
from bank_import.models import BankAccount, BankTransaction
from bank_import.brs_service import compute_comprehensive_brs

user = User.objects.filter(username="Shadab").first()

print("=== 1. GL CASH BOOK VS GL BANK ACCOUNT ===")
cash_la = LedgerAccount.objects.filter(owner=user, code__in=["CASH", "PETTY_CASH"]).first()
if cash_la:
    dr_c = LedgerEntry.objects.filter(account=cash_la).aggregate(Sum("debit"))["debit__sum"] or 0
    cr_c = LedgerEntry.objects.filter(account=cash_la).aggregate(Sum("credit"))["credit__sum"] or 0
    print(f"GL Cash Book (Account: {cash_la.code} - {cash_la.name}): Dr = ₹{dr_c}, Cr = ₹{cr_c}, Net Balance = ₹{dr_c - cr_c}")

bank_la = LedgerAccount.objects.filter(owner=user, code="BANK").first()
if bank_la:
    dr_b = LedgerEntry.objects.filter(account=bank_la).aggregate(Sum("debit"))["debit__sum"] or 0
    cr_b = LedgerEntry.objects.filter(account=bank_la).aggregate(Sum("credit"))["credit__sum"] or 0
    print(f"GL Bank Account (Account: {bank_la.code} - {bank_la.name}): Dr = ₹{dr_b}, Cr = ₹{cr_b}, Net Balance = ₹{dr_b - cr_b}")

print(f"Difference between GL Bank (₹{dr_b - cr_b}) and GL Cash (₹{dr_c - cr_c}): ₹{(dr_b - cr_b) - (dr_c - cr_c)}")

print("\n=== 2. GL BANK ACCOUNT PRE-TEST VS CURRENT ===")
dr_excl = LedgerEntry.objects.filter(account=bank_la).exclude(id__in=[1023, 1026, 1028]).aggregate(Sum("debit"))["debit__sum"] or 0
cr_excl = LedgerEntry.objects.filter(account=bank_la).exclude(id__in=[1023, 1026, 1028]).aggregate(Sum("credit"))["credit__sum"] or 0
print(f"GL Bank Account excluding Step 73.4 test txns (1023, 1026, 1028): Net = ₹{dr_excl - cr_excl}")
print(f"GL Bank Account current with Step 73.4 test txns: Net = ₹{dr_b - cr_b}")
print(f"Delta on GL Bank Account: ₹{(dr_b - cr_b) - (dr_excl - cr_excl)} (+1250 Dr - 850 Cr - 150 Cr = +250.00)")

print("\n=== 3. BRS ADJUSTED CASH BOOK ===")
brs = compute_comprehensive_brs(user, 1)
print(f"BRS Bank Statement Balance: ₹{brs['bank_statement_balance']}")
print(f"BRS Cash Book Balance (from GL BANK): ₹{brs['cash_book_balance']}")
print(f"BRS Direct Credits accounted: ₹{brs['direct_credits']}")
print(f"BRS Direct Debits accounted: ₹{brs['direct_debits']}")
print(f"BRS Adjusted Cash Book Balance: ₹{brs['adjusted_cash_book']}")
print(f"BRS Net Discrepancy: ₹{brs['unexplained_difference']}")

print("\n=== 4. CHECK UNRECONCILED BANK TRANSACTIONS IN BRS ===")
for t in BankTransaction.objects.filter(account_id=1, reconciliation_status="unreconciled"):
    print(f"BankTransaction #{t.id}: Date {t.transaction_date} | {t.amount} ({t.transaction_type}) | Ref: {t.reference_number}")
