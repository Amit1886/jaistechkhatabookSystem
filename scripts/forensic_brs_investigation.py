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
from django.contrib.auth import get_user_model
from django.db.models import Sum

from bank_import.models import BankAccount, BankTransaction
from ledger.models import LedgerAccount, LedgerEntry
from bank_import.brs_service import compute_comprehensive_brs

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()

print("="*70)
print("PHASE 5: DEEP FORENSIC BRS VARIANCE INVESTIGATION")
print("="*70)

# Target Account: HDFC Bank Corporate
account = BankAccount.objects.filter(account_number_masked__contains="9821").first()
print(f"Bank Account: {account.account_holder_name} ({account.account_number_masked})")
print(f"  Bank: {account.connection.bank.name} [{account.connection.bank.provider_type}]")
print(f"  Account Current Balance (from provider/statement): ₹{account.current_balance}")
print(f"  Configured Opening Balance on Model: ₹{account.opening_balance} (Date: {account.opening_date})")

# 1. Statement Transactions
txns = BankTransaction.objects.filter(account=account).order_by("transaction_date", "id")
print(f"\nTotal Statement Transactions in DB for this Account: {txns.count()}")
for t in txns:
    print(f"  Txn #{t.id} | Date: {t.transaction_date} | Type: {t.transaction_type:6} | Amount: ₹{t.amount:10} | Status: {t.reconciliation_status:12} | Ref: {t.reference_number:15} | Desc: {t.description}")

stmt_credits = txns.filter(transaction_type=BankTransaction.TxnType.CREDIT).aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
stmt_debits = txns.filter(transaction_type=BankTransaction.TxnType.DEBIT).aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
print(f"  Total Statement Credits: ₹{stmt_credits}")
print(f"  Total Statement Debits:  ₹{stmt_debits}")
print(f"  Net Movement:            ₹{stmt_credits - stmt_debits}")

# 2. General Ledger Cash Book Account
gl_bank = account.ledger_account
if not gl_bank:
    gl_bank = LedgerAccount.objects.filter(code="BANK", owner=shadab).first()
print(f"\nGeneral Ledger Bank Account: {gl_bank.name} (Code: {gl_bank.code}, ID: {gl_bank.id})")
gl_entries = LedgerEntry.objects.filter(account=gl_bank).order_by("created_at")
print(f"  Total GL Entries: {gl_entries.count()}")
gl_dr = gl_entries.aggregate(Sum("debit"))["debit__sum"] or Decimal("0.00")
gl_cr = gl_entries.aggregate(Sum("credit"))["credit__sum"] or Decimal("0.00")
print(f"  Total Ledger Debits (Deposits): ₹{gl_dr}")
print(f"  Total Ledger Credits (Payments): ₹{gl_cr}")
print(f"  Cash Book Closing Balance:      ₹{gl_dr - gl_cr}")

# Earliest and latest ledger entry dates
if gl_entries.exists():
    first_entry = gl_entries.first()
    last_entry = gl_entries.last()
    print(f"  First GL Entry: ID #{first_entry.id} on {first_entry.created_at.date() if hasattr(first_entry, 'created_at') else 'N/A'}")
    print(f"  Last GL Entry:  ID #{last_entry.id} on {last_entry.created_at.date() if hasattr(last_entry, 'created_at') else 'N/A'}")

# 3. Check for any Opening Balance Voucher in General Ledger
opening_entries = LedgerEntry.objects.filter(
    account=gl_bank,
    transaction__narration__icontains="opening"
)
print(f"\nGL Opening Balance Entries for Bank: {opening_entries.count()}")
if opening_entries.exists():
    for oe in opening_entries:
        print(f"  Opening Entry #{oe.id}: DR=₹{oe.debit}, CR=₹{oe.credit}, Narration={oe.transaction.narration}")
else:
    print("  -> ZERO opening balance vouchers exist for the Bank ledger account!")

# 4. Math Breakdown & Status Verdict
brs_data = compute_comprehensive_brs(shadab, account.id)
print("\n" + "="*70)
print("BRS MATHEMATICAL PROOF & EVIDENCE SUMMARY:")
print(f"  Bank Statement Closing Balance ($B_stmt$):   ₹{brs_data['bank_statement_balance']}")
print(f"  Cash Book (GL) Balance ($B_gl$):             ₹{brs_data['cash_book_balance']}")
print(f"  Direct Unreconciled Credits ($+C_direct$):   +₹{brs_data['direct_credits']}")
print(f"  Direct Unreconciled Debits ($-D_direct$):    -₹{brs_data['direct_debits']}")
print(f"  Adjusted Cash Book Balance:                  ₹{brs_data['adjusted_cash_book']}")
print(f"  Unexplained Variance:                        ₹{brs_data['unexplained_difference']}")
print(f"  Status Verdict:                              {brs_data['status_verdict']}")
print(f"  Explanation Note:                            {brs_data['explanation_note']}")
print("="*70)

