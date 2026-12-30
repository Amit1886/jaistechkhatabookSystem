import os
import sys
import django

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from bank_import.models import BankTransaction, BankAccount
from ledger.models import LedgerEntry, LedgerTransaction, LedgerAccount
from commerce.models import Order, Invoice, Payment

bt = BankTransaction.objects.filter(id=24).first()
print("=== BANK TRANSACTION #24 ===")
if bt:
    print(f"ID: {bt.id}")
    print(f"Account: {bt.account} (ID: {bt.account.id})")
    print(f"Amount: {bt.amount} ({bt.transaction_type})")
    print(f"Description: '{bt.description}'")
    print(f"Reference: '{bt.reference_number}'")
    print(f"Counterparty: '{bt.counterparty_name}'")
    print(f"Counterparty Account: '{bt.counterparty_account}'")
    print(f"Reconciliation Status: '{bt.reconciliation_status}'")
    print(f"Date: {bt.transaction_date}")
    print(f"Matched Ledger Entry ID: {bt.matched_ledger_entry_id}")
    print(f"Reconciliation Notes: '{bt.reconciliation_notes}'")
else:
    print("Bank Transaction #24 NOT FOUND!")

if bt and bt.matched_ledger_entry:
    le = bt.matched_ledger_entry
    print(f"\n=== MATCHED LEDGER ENTRY #{le.id} ===")
    print(f"Account: {le.account} (ID: {le.account.id}, Code: {le.account.code}, Name: {le.account.name}, Type: {le.account.account_type})")
    print(f"Debit: {le.debit}, Credit: {le.credit}")
    print(f"Description: '{le.description}'")
    print(f"Party: {le.party}")
    print(f"Transaction (Voucher): {le.transaction} (ID: {le.transaction.id if le.transaction else None})")
    
    if le.transaction:
        lt = le.transaction
        print(f"\n=== VOUCHER (LedgerTransaction) #{lt.id} ===")
        print(f"Voucher No / Ref: {lt.reference_no}")
        print(f"Voucher Type: {getattr(lt, 'voucher_type', None)}")
        print(f"Date: {lt.date}")
        print(f"Description: '{lt.description}'")
        print(f"Status: {getattr(lt, 'status', None)}")
        print(f"Created By: {lt.created_by}")
        print(f"\nAll lines in Voucher #{lt.id}:")
        for line in lt.entries.all():
            print(f" - Line #{line.id}: Account [{line.account.code}] '{line.account.name}' (ID: {line.account.id}, Type: {line.account.account_type}), Dr: {line.debit}, Cr: {line.credit}, Party: {line.party}, Desc: '{line.description}'")

# Check Kotak Bank Account and its GL Mapping
kotak_ba = BankAccount.objects.filter(id=5).first()
print(f"\n=== BANK ACCOUNT #5 (Kotak) ===")
if kotak_ba:
    print(f"Account Holder: {kotak_ba.account_holder_name}")
    print(f"Account No Masked: {kotak_ba.account_number_masked}")
    print(f"Mapped ledger_account: {kotak_ba.ledger_account} (ID: {kotak_ba.ledger_account_id if kotak_ba.ledger_account else None})")

# Check GL Account #174
acct_174 = LedgerAccount.objects.filter(id=174).first()
print(f"\n=== GL ACCOUNT #174 ===")
if acct_174:
    print(f"ID: {acct_174.id}, Code: {acct_174.code}, Name: {acct_174.name}, Type: {acct_174.account_type}, Owner: {acct_174.owner}")

# Check GL Account #5 (BANK)
acct_5 = LedgerAccount.objects.filter(id=5).first()
print(f"\n=== GL ACCOUNT #5 ===")
if acct_5:
    print(f"ID: {acct_5.id}, Code: {acct_5.code}, Name: {acct_5.name}, Type: {acct_5.account_type}, Owner: {acct_5.owner}")

# Search for any source record matching UPI20261115992 or 4500
print("\n=== SEARCH FOR SOURCE RECORD MATCHING UPI20261115992 OR 4500 ===")
from khata.models import Transaction as KhataTransaction
from accounts.models import Expense

orders = Order.objects.filter(total_amount=4500)
print(f"Orders with amount 4500: {list(orders)}")
invoices = Invoice.objects.filter(total_amount=4500)
print(f"Invoices with total_amount 4500: {list(invoices)}")
payments = Payment.objects.filter(amount=4500)
print(f"Payments with amount 4500: {[(p.id, p.payment_reference, p.invoice_id) for p in payments]}")
khata_txns = KhataTransaction.objects.filter(amount=4500)
print(f"Khata transactions with amount 4500: {list(khata_txns)}")
expenses = Expense.objects.filter(amount=4500)
print(f"Expenses with amount 4500: {list(expenses)}")

ref_payments = Payment.objects.filter(payment_reference__icontains="UPI20261115992")
print(f"Payments with ref UPI20261115992: {list(ref_payments)}")
