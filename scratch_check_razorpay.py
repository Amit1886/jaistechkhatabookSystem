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
print("Transactions with razorpay in description or counterparty:")
for t in BankTransaction.objects.filter(description__icontains="razorpay"):
    print(f"  Txn #{t.id}: acct={t.account_id}, ref={t.reference_number}, amt={t.amount}, desc={t.description}")
