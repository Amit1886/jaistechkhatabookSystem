import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()
from decimal import Decimal

from bank_import.models import BankAccount, BankTransaction, BankImportLog
from ledger.models import LedgerAccount, LedgerEntry
from django.contrib.auth import get_user_model

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first() or User.objects.filter(is_superuser=True).first()

print("="*60)
print("INDEPENDENT BRS FINANCIAL AUDIT SCRIPT")
print("="*60)

account = BankAccount.objects.filter(account_number_masked__contains="9821").first() or BankAccount.objects.first()
print(f"Bank Account: {account.account_holder_name} ({account.account_number_masked})")
print(f"Opening Balance on model: {account.opening_balance}, Opening Date: {account.opening_date}")
print(f"Current Account Balance (cached/statement): {account.current_balance}")

# 1. Statement transactions
txns = BankTransaction.objects.filter(account=account)
print(f"\nTotal Bank Transactions in DB for this account: {txns.count()}")
total_stmt_credits = sum((t.amount for t in txns if t.transaction_type == BankTransaction.TxnType.CREDIT), Decimal("0.00"))
total_stmt_debits = sum((t.amount for t in txns if t.transaction_type == BankTransaction.TxnType.DEBIT), Decimal("0.00"))
print(f"Sum Statement Credits: ₹{total_stmt_credits}")
print(f"Sum Statement Debits: ₹{total_stmt_debits}")
print(f"Net Statement Movement: ₹{total_stmt_credits - total_stmt_debits}")

print("\nIndividual Transactions:")
for t in txns.order_by("transaction_date", "id"):
    print(f"  ID: {t.id} | Date: {t.transaction_date} | Type: {t.transaction_type} | Amt: ₹{t.amount} | Match: {t.reconciliation_status} | Desc: {t.description[:40]}")

# 2. General Ledger Account
gl_bank = account.ledger_account
if not gl_bank:
    gl_bank = LedgerAccount.objects.filter(code="BANK", owner=shadab).first()
if not gl_bank:
    gl_bank = LedgerAccount.objects.filter(name__icontains="Bank", owner=shadab).first()
print(f"\nGeneral Ledger Bank Account: {gl_bank.name} (Code: {gl_bank.code}, ID: {gl_bank.id})")
gl_entries = LedgerEntry.objects.filter(account=gl_bank).order_by("created_at")
print(f"Total GL Entries: {gl_entries.count()}")
gl_dr = sum((e.debit for e in gl_entries), Decimal("0.00"))
gl_cr = sum((e.credit for e in gl_entries), Decimal("0.00"))
print(f"Sum GL Debits (Receipts into bank): ₹{gl_dr}")
print(f"Sum GL Credits (Payments from bank): ₹{gl_cr}")
print(f"Net GL Balance (DR - CR): ₹{gl_dr - gl_cr}")

# 3. Direct statement adjustments
unreconciled_credits = BankTransaction.objects.filter(
    account=account,
    transaction_type=BankTransaction.TxnType.CREDIT,
    reconciliation_status=BankTransaction.ReconciliationStatus.UNRECONCILED
)
unreconciled_debits = BankTransaction.objects.filter(
    account=account,
    transaction_type=BankTransaction.TxnType.DEBIT,
    reconciliation_status=BankTransaction.ReconciliationStatus.UNRECONCILED
)

sum_unrec_credits = sum((t.amount for t in unreconciled_credits), Decimal("0.00"))
sum_unrec_debits = sum((t.amount for t in unreconciled_debits), Decimal("0.00"))

print(f"\nUnreconciled Statement Credits: ₹{sum_unrec_credits} ({unreconciled_credits.count()} txns)")
for t in unreconciled_credits:
    print(f"  - ₹{t.amount} : {t.description}")
print(f"Unreconciled Statement Debits: ₹{sum_unrec_debits} ({unreconciled_debits.count()} txns)")
for t in unreconciled_debits:
    print(f"  - ₹{t.amount} : {t.description}")

# 4. Math verification
stmt_bal = account.current_balance
cash_book_bal = gl_dr - gl_cr
adj_cash_book = cash_book_bal + sum_unrec_credits - sum_unrec_debits
variance = stmt_bal - adj_cash_book

print("\n" + "="*60)
print("MATHEMATICAL FORMULA RECONCILIATION SUMMARY:")
print(f"Bank Statement Closing Balance:   ₹{stmt_bal}")
print(f"Cash Book (GL) Balance:           ₹{cash_book_bal}")
print(f"(+) Direct Statement Credits:     +₹{sum_unrec_credits}")
print(f"(-) Direct Statement Debits:      -₹{sum_unrec_debits}")
print(f"(=) Adjusted Cash Book:           ₹{adj_cash_book}")
print(f"Unexplained Variance:             ₹{variance}")
print(f"Variance exactly 222,610.25?      {variance == Decimal('222610.25')}")
print("="*60)
