import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from commerce.models import Payment

p_all = Payment.objects.filter(invoice__order__owner__id=1)
p_not_deleted = p_all.filter(is_deleted=False)
p_deleted = p_all.filter(is_deleted=True)

print(f"Total payments for Shadab: {p_all.count()}")
print(f"Non-deleted payments (is_deleted=False): {p_not_deleted.count()}")
print(f"Deleted payments (is_deleted=True): {p_deleted.count()}")
for dp in p_deleted:
    print(f"  Deleted Payment ID: {dp.id}, Amount: {dp.amount}, Note: {dp.notes}")

