import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.contrib.auth import get_user_model
from khataapp.models import Party
from commerce.models import Order

User = get_user_model()
u = User.objects.filter(username="Shadab").first() or User.objects.first()
print("User:", u.username)
print("Suppliers count:", Party.objects.filter(owner=u, party_type="supplier").count())
for p in Party.objects.filter(owner=u, party_type="supplier"):
    print(f"Supplier: ID={p.id}, Name={p.name}, Phone={getattr(p, 'phone', 'N/A')}, OpeningBal={p.opening_balance}")
print("Purchase orders count:", Order.objects.filter(owner=u, order_type="PURCHASE").count())
