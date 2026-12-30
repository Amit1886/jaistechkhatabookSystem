import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from ledger.models import LedgerEntry

for le in LedgerEntry.objects.filter(transaction_id=405):
    print(f"Entry #{le.id}: account={le.account_id} ({le.account.code} - {le.account.name}), Dr={le.debit}, Cr={le.credit}, party={le.party_id}")
