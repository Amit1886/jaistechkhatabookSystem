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

txn = BankTransaction.objects.get(id=24)
print(f"Recon notes: {txn.reconciliation_notes}")
print(f"Matched invoice: {txn.matched_invoice_id}")
print(f"Matched payment: {txn.matched_payment_id}")
print(f"Matched expense: {txn.matched_expense_id}")
for k, v in txn.raw_payload.items():
    if k != "gl_correction_request":
        print(f"  {k}: {v}")
