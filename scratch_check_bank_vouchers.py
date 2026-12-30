import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from ledger.models import LedgerTransaction

for lt in LedgerTransaction.objects.filter(reference_type__icontains="BankTransaction"):
    print(f"Voucher #{lt.id}: type={lt.voucher_type}, ref_type={lt.reference_type}, ref_id={lt.reference_id}, total={lt.total_debit}, narration={lt.narration}")
