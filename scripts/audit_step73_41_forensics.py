import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
django.setup()

from bank_import.models import BankTransaction, BankAccount
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry
from decimal import Decimal

print("=== 1. BANK TRANSACTION #1 ===")
bt1 = BankTransaction.objects.filter(pk=1).first()
if bt1:
    bname = bt1.account.connection.bank.name if bt1.account and bt1.account.connection and bt1.account.connection.bank else 'N/A'
    print(f"ID: {bt1.id}")
    print(f"Account ID: {bt1.account_id} ({bt1.account.account_holder_name} - {bname})")
    print(f"Transaction Type: {bt1.transaction_type}")
    print(f"Amount: {bt1.amount}")
    print(f"Description: {bt1.description}")
    print(f"Reference Number: {bt1.reference_number}")
    print(f"Provider Txn ID: {getattr(bt1, 'provider_transaction_id', 'N/A')}")
    print(f"Reconciliation Status: {bt1.reconciliation_status}")
    print(f"Matched Ledger Entry ID: {bt1.matched_ledger_entry_id}")
    print(f"Matched Invoice ID: {getattr(bt1, 'matched_invoice_id', 'N/A')}")
    print(f"Matched Payment ID: {getattr(bt1, 'matched_payment_id', 'N/A')}")
    print(f"Matched Expense ID: {getattr(bt1, 'matched_expense_id', 'N/A')}")

print("\n=== 2. CHART OF ACCOUNTS & BANK ACCOUNTS ===")
gl_ids = [5, 173, 174, 175]
for gid in gl_ids:
    acc = LedgerAccount.objects.filter(pk=gid).first()
    if acc:
        bas = BankAccount.objects.filter(ledger_account_id=gid)
        ba_info = ", ".join([f"BA #{b.id} ({b.account_holder_name} - {b.account_number_masked})" for b in bas]) if bas.exists() else "None"
        entries = LedgerEntry.objects.filter(account_id=gid)
        total_dr = sum(e.debit for e in entries)
        total_cr = sum(e.credit for e in entries)
        net_dr = total_dr - total_cr
        print(f"GL #{acc.id} | Code: {acc.code} | Name: {acc.name} | Type: {acc.account_type} | BA Mapping: {ba_info} | Dr: {total_dr} | Cr: {total_cr} | Net Dr: {net_dr}")
    else:
        print(f"GL #{gid} NOT FOUND")

print("\n=== ALL BANK ACCOUNTS IN SYSTEM ===")
for ba in BankAccount.objects.all().order_by('id'):
    bname = ba.connection.bank.name if ba.connection and ba.connection.bank else 'N/A'
    gl_name = f"GL #{ba.ledger_account_id} ({ba.ledger_account.name})" if ba.ledger_account else "None"
    print(f"BA #{ba.id} | Bank: {bname} | Holder: {ba.account_holder_name} | Masked: {ba.account_number_masked} | GL: {gl_name}")

print("\n=== 3. VOUCHER #405 & #406 (LedgerTransaction) ===")
for t_id in [405, 406]:
    t = LedgerTransaction.objects.filter(pk=t_id).first()
    if t:
        print(f"Txn/Voucher #{t.id} | Type: {t.voucher_type} | Narration: {t.narration} | Date: {t.date} | Created At: {t.created_at}")
    else:
        print(f"Txn/Voucher #{t_id} NOT FOUND")

print("\n=== LEDGER ENTRIES #1031-#1034 ===")
for eid in [1031, 1032, 1033, 1034]:
    e = LedgerEntry.objects.filter(pk=eid).first()
    if e:
        print(f"Entry #{e.id} | Txn #{e.transaction_id} | GL #{e.account_id} ({e.account.code} - {e.account.name}) | Debit: {e.debit} | Credit: {e.credit} | Line: {e.line_no} | Desc: {e.description} | Created At: {e.created_at}")
    else:
        print(f"Entry #{eid} NOT FOUND")

print("\n=== 4. TRIAL BALANCE AUDIT ===")
all_entries = LedgerEntry.objects.all()
total_debits = sum(e.debit for e in all_entries)
total_credits = sum(e.credit for e in all_entries)
diff = total_debits - total_credits
print(f"Total Ledger Entries: {all_entries.count()}")
print(f"Trial Balance Debit Total: {total_debits}")
print(f"Trial Balance Credit Total: {total_credits}")
print(f"Trial Balance Variance: {diff}")
