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
from khataapp.models import Party
from bank_import.brs_service import compute_comprehensive_brs

user = User.objects.filter(username="Shadab").first()

print("=== CHECKING DOWNSTREAM REPORTS & BALANCES ===")

# 1. Party 95 Balance
p = Party.objects.filter(id=95).first()
la = LedgerAccount.objects.filter(id=172).first()
if la:
    dr = LedgerEntry.objects.filter(account=la).aggregate(Sum("debit"))["debit__sum"] or 0
    cr = LedgerEntry.objects.filter(account=la).aggregate(Sum("credit"))["credit__sum"] or 0
    print(f"Party #95 LedgerAccount {la.code}: Total Dr=₹{dr}, Total Cr=₹{cr}, Net Balance=₹{dr - cr}")

# 2. GL Bank Account (#BANK)
bank_la = LedgerAccount.objects.filter(code="BANK").first()
if bank_la:
    dr_all = LedgerEntry.objects.filter(account=bank_la).aggregate(Sum("debit"))["debit__sum"] or 0
    cr_all = LedgerEntry.objects.filter(account=bank_la).aggregate(Sum("credit"))["credit__sum"] or 0
    net_all = dr_all - cr_all

    dr_excl = LedgerEntry.objects.filter(account=bank_la).exclude(id__in=[1023, 1026, 1028]).aggregate(Sum("debit"))["debit__sum"] or 0
    cr_excl = LedgerEntry.objects.filter(account=bank_la).exclude(id__in=[1023, 1026, 1028]).aggregate(Sum("credit"))["credit__sum"] or 0
    net_excl = dr_excl - cr_excl
    print(f"GL Bank Account (#BANK):")
    print(f"  Current with test txns: Dr=₹{dr_all}, Cr=₹{cr_all}, Net=₹{net_all}")
    print(f"  Excluding test txns (IDs 1023, 1026, 1028): Dr=₹{dr_excl}, Cr=₹{cr_excl}, Net=₹{net_excl}")
    print(f"  Net difference on Bank GL: ₹{net_all - net_excl} (+1250 dr - 850 cr - 150 cr = +250.00 net increase)")

# 3. Check BRS calculation
brs_hdfc = compute_comprehensive_brs(user, 1)
print(f"\nBRS Calculation for HDFC Account (ID 1):")
print(f"  Statement Closing Balance: ₹{brs_hdfc['bank_statement_balance']}")
print(f"  Cash Book Balance: ₹{brs_hdfc['cash_book_balance']}")
print(f"  Direct Credits: ₹{brs_hdfc['direct_credits']}")
print(f"  Direct Debits: ₹{brs_hdfc['direct_debits']}")
print(f"  Adjusted Cash Book Balance: ₹{brs_hdfc['adjusted_cash_book']}")
print(f"  Net Discrepancy / Variance: ₹{brs_hdfc['unexplained_difference']}")
print(f"  Status Verdict: {brs_hdfc['status_verdict']}")
