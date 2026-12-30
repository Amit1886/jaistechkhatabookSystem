import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from ledger.models import StockLedger
print("StockLedger count:", StockLedger.objects.count())
movements = set(StockLedger.objects.values_list("movement", flat=True))
print("Movements found:", movements)
ref_types = set(StockLedger.objects.values_list("reference_type", flat=True))
print("Ref types found:", ref_types)

for sl in StockLedger.objects.all()[:10]:
    print(f"ID={sl.id}, Date={sl.date}, Product={sl.product_id}, Movement={sl.movement}, In={sl.quantity_in}, Out={sl.quantity_out}, RefType={sl.reference_type}, RefId={sl.reference_id}")
