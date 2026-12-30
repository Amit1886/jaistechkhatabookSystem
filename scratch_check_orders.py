import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from commerce.models import Order, Invoice, OrderItem
from django.db.models import Count

for r in Order.objects.values("order_type").annotate(c=Count("id")):
    print(f"Order type: {r['order_type']}, count: {r['c']}")

print("\nSample orders:")
for o in Order.objects.all()[:5]:
    print(f"Order #{o.id}: type={o.order_type}, status={o.status}, party={o.party_id}, total={o.total_amount()}")
