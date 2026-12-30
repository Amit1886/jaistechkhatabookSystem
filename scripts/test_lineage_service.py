import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "1")

import django
django.setup()

from django.contrib.auth import get_user_model
from bank_import.models import BankTransaction
from bank_import.transaction_lineage import TransactionLineageService

User = get_user_model()
user = User.objects.filter(username="Shadab").first() or User.objects.filter(is_superuser=True).first()

txn24 = BankTransaction.objects.filter(id=24).first()
if txn24:
    lineage = TransactionLineageService.get_bank_transaction_lineage(txn24, user)
    print("=== TXN #24 LINEAGE ===")
    print("Bank Txn:", lineage["bank_transaction"])
    print("Import Batch:", lineage["import_batch"])
    print("Ledger Txn:", lineage["ledger_transaction"])
    print("Journal Entries:", len(lineage["journal_entries"]))
    for je in lineage["journal_entries"]:
        print("  JE:", je)
    print("Timeline Events:", len(lineage["timeline"]))
    for tl in lineage["timeline"]:
        print("  TL:", tl["badge"], tl["title"])
else:
    print("Txn #24 not found!")
