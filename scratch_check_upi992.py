import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from bank_import.models import BankTransaction

for tid in [1, 24, 27]:
    t = BankTransaction.objects.get(id=tid)
    print(f"Txn #{t.id}:")
    print(f"  Account: #{t.account_id} - {t.account.connection.bank.bank_code} ({t.account.account_number_masked})")
    print(f"  Date: {t.transaction_date}")
    print(f"  Amount: {t.amount} ({t.transaction_type})")
    print(f"  Ref: {t.reference_number}")
    print(f"  Status: {t.reconciliation_status}")
    print(f"  Matched Entry: {t.matched_ledger_entry_id}")
    print(f"  Reconciliation Notes: {t.reconciliation_notes}")
    print(f"  Raw Provider Txn ID: {t.provider_transaction_id}")
    print("-" * 40)
