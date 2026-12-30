import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from procurement.models import SupplierProduct
print("SupplierProduct count:", SupplierProduct.objects.count())
for sp in SupplierProduct.objects.all()[:10]:
    print(f"Product: {sp.product.name} | Supplier: {sp.supplier.name} | Price: {sp.price}")
