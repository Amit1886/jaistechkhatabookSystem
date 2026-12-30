import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from khataapp.models import Transaction as KhataTransaction, Party
from ledger.models import LedgerTransaction, LedgerEntry, LedgerAccount
from bank_import.models import BankTransaction

print("=== FORENSIC INVENTORY: TEST-DATA POSTINGS ===")

# 1. KhataTransaction records
print("\n--- KhataTransaction (86, 87, 88) ---")
for kt in KhataTransaction.objects.filter(id__in=[86, 87, 88]):
    print(f"ID={kt.id} | Party={kt.party.name} (#{kt.party.id}) | Type={kt.txn_type} | Amt={kt.amount} | Date={kt.date} | Notes='{kt.notes}' | VoucherType={kt.voucher_type} | Created={kt.created_at} | By={kt.created_by}")

# 2. LedgerTransaction records
print("\n--- LedgerTransaction (401, 402, 403) ---")
for lt in LedgerTransaction.objects.filter(id__in=[401, 402, 403]):
    print(f"ID={lt.id} | VType={lt.voucher_type} | Date={lt.date} | Ref={lt.reference_type} #{lt.reference_id} | Created={lt.created_at}")

# 3. LedgerEntry records
print("\n--- LedgerEntry (1023–1028) ---")
for le in LedgerEntry.objects.filter(id__in=range(1023, 1029)).select_related("account", "transaction"):
    print(f"ID={le.id} | TxnID={le.transaction.id} | Line={le.line_no} | Acc={le.account.code} ({le.account.name}) | Dr={le.debit} | Cr={le.credit} | Desc='{le.description}'")

# 4. BankTransaction records
print("\n--- BankTransaction (21, 22, 23) ---")
for bt in BankTransaction.objects.filter(id__in=[21, 22, 23]).select_related("account", "account__connection__bank"):
    print(f"ID={bt.id} | Acc={bt.account.account_number_masked} ({bt.account.connection.bank.name}) | Type={bt.transaction_type} | Amt={bt.amount} | Date={bt.transaction_date} | Ref={bt.reference_number} | Status={bt.reconciliation_status} | ProviderID={bt.provider_transaction_id} | Desc='{bt.description}'")

# 5. Party 95 & LedgerAccount 172
print("\n--- Party 95 & LedgerAccount 172 ---")
p = Party.objects.filter(id=95).first()
if p:
    print(f"Party #{p.id}: Name='{p.name}', Type={p.party_type}, TotalDue={p.total_due}, Created={p.created_at}")
la = LedgerAccount.objects.filter(id=172).first()
if la:
    print(f"LedgerAccount #{la.id}: Code={la.code}, Name='{la.name}', Type={la.account_type}, PartyID={la.party_id}")
