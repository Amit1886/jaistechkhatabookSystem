import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from ledger.models import StockLedger
from django.db.models import Count, Sum

for r in StockLedger.objects.values("movement", "reference_type").annotate(c=Count("id"), in_sum=Sum("quantity_in"), out_sum=Sum("quantity_out")):
    print(r)

print("\nSample StockLedger rows:")
for sl in StockLedger.objects.all()[:5]:
    print(f"SL #{sl.id}: prod={sl.product_id} ({sl.product.name}), m={sl.movement}, in={sl.quantity_in}, out={sl.quantity_out}, ref={sl.reference_type}:{sl.reference_id}")
