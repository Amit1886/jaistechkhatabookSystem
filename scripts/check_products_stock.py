import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from commerce.models import Product
for p in Product.objects.all()[:10]:
    print(f"ID={p.id} | Name={p.name} | stock={p.stock} | min_stock={p.min_stock} | price={p.price} | owner={p.owner}")
