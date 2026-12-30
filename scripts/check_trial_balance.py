import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from decimal import Decimal
from django.db.models import Sum
from ledger.models import LedgerEntry

dr_sum = LedgerEntry.objects.aggregate(Sum("debit"))["debit__sum"] or Decimal("0.00")
cr_sum = LedgerEntry.objects.aggregate(Sum("credit"))["credit__sum"] or Decimal("0.00")

print(f"General Ledger Trial Balance:")
print(f"  Total Debit Sum:  ₹{dr_sum}")
print(f"  Total Credit Sum: ₹{cr_sum}")
print(f"  Equality Verified: {dr_sum == cr_sum}")

