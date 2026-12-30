import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from bank_import.models import BankAccount, BankTransaction
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry

print("=" * 80)
print("SECTION B: INSPECTION OF ALL 6 BANK ACCOUNTS")
print("=" * 80)
for ba in BankAccount.objects.all().order_by('id'):
    print(f"BA #{ba.id}:")
    print(f"  Bank: {ba.connection.bank.name} ({ba.connection.bank.bank_code})")
    print(f"  Account Number Masked: {ba.account_number_masked}")
    print(f"  Account Number Hash: {ba.account_number_hash}")
    print(f"  Account Holder: {ba.account_holder_name}")
    print(f"  Is Active: {ba.is_active}")
    print(f"  Connection ID: {ba.connection_id} (Status: {ba.connection.status})")
    print(f"  Owner: {ba.connection.owner.username if ba.connection and ba.connection.owner else 'None'}")
    print(f"  Company: {ba.connection.company_id} | Branch: {ba.connection.branch_id}")
    print(f"  LedgerAccount ID: {ba.ledger_account_id}")
    if ba.ledger_account:
        print(f"  LedgerAccount Code/Name: {ba.ledger_account.code} - {ba.ledger_account.name}")
        print(f"  LedgerAccount Owner: {ba.ledger_account.owner.username if ba.ledger_account.owner else 'None'}")
        print(f"  LedgerAccount Type: {ba.ledger_account.account_type}")
    print("-" * 40)

print("\n" * 2)
print("=" * 80)
print("SECTION C: INSPECTION OF BANK TRANSACTION #24, VOUCHER #405, LINES")
print("=" * 80)
bt24 = BankTransaction.objects.get(id=24)
print(f"BT24:")
print(f"  Amount: {bt24.amount}")
print(f"  Txn Type: {bt24.transaction_type}")
print(f"  Ref Number: {bt24.reference_number}")
print(f"  Description: {bt24.description}")
print(f"  Status: {bt24.reconciliation_status}")
print(f"  Matched Ledger Entry: {bt24.matched_ledger_entry_id}")
print(f"  Account ID: {bt24.account_id}")
print(f"  Raw Payload: {bt24.raw_payload}")

v405 = LedgerTransaction.objects.filter(id=405).first()
if v405:
    print(f"\nVoucher #405:")
    print(f"  Voucher Type: {v405.voucher_type}")
    print(f"  Reference No: {v405.reference_no}")
    print(f"  Reference Type: {v405.reference_type}")
    print(f"  Reference ID: {v405.reference_id}")
    print(f"  Owner: {v405.owner.username if v405.owner else 'None'}")
    print(f"  Date: {v405.date}")
    print(f"  Narration: {v405.narration}")
    for e in v405.entries.all():
        print(f"    Line #{e.id}: Account {e.account_id} ({e.account.code} - {e.account.name}) | Dr: {e.debit} | Cr: {e.credit}")
else:
    print("\nVoucher #405 NOT FOUND!")
