import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from khataapp.models import SupplierPayment
print("SupplierPayment count:", SupplierPayment.objects.count())
for sp in SupplierPayment.objects.all()[:10]:
    print(f"ID={sp.id}, supplier={sp.supplier_id}, order={sp.order_id}, amount={sp.amount}, mode={sp.payment_mode}")
