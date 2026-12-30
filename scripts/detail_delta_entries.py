import os, sys
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from ledger.models import LedgerEntry, LedgerTransaction
from khataapp.models import Transaction as KhataTransaction

print("=== DETAIL OF THE 3 NEW KHATA TRANSACTIONS CREATED BY TEST STATEMENT IMPORT ===")
for kt in KhataTransaction.objects.filter(id__in=[86, 87, 88]):
    print(f"KhataTransaction ID: {kt.id}")
    print(f"  Party: {kt.party.name} (ID: {kt.party.id}, Type: {kt.party.party_type})")
    print(f"  Type: {kt.txn_type}")
    print(f"  Amount: {kt.amount}")
    print(f"  Date: {kt.date}")
    print(f"  Notes: {kt.notes}")
    print(f"  Voucher Type: {kt.voucher_type}")
    print(f"  Created By: {kt.created_by.username if kt.created_by else 'None'}")
    print(f"  Created At: {kt.created_at}")

print("\n=== DETAIL OF CORRESPONDING LEDGER TRANSACTIONS & ENTRIES ===")
for lt in LedgerTransaction.objects.filter(reference_type="khataapp.Transaction", reference_id__in=[86, 87, 88]):
    print(f"\nLedgerTransaction ID: {lt.id}")
    print(f"  Voucher Type: {lt.voucher_type}")
    print(f"  Date: {lt.date}")
    print(f"  Reference: {lt.reference_type} #{lt.reference_id}")
    print(f"  Created At: {lt.created_at}")
    for le in lt.entries.all().select_related("account"):
        print(f"    Line {le.line_no}: Entry ID={le.id} | Account={le.account.code} ({le.account.name}) | Debit={le.debit} | Credit={le.credit} | Description='{le.description}'")
