import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from commerce.models import Inventory
print("Inventory count:", Inventory.objects.count())
for inv in Inventory.objects.all()[:5]:
    print(inv.product.name, inv.stock)
