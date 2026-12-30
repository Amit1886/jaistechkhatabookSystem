import os, sys, django
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()
from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse

u = get_user_model().objects.filter(is_superuser=True).first()
c = Client()
c.force_login(u)

url = reverse("bank_import:transaction_lineage", args=[24])
r = c.get(url)
print(f"Status: {r.status_code}")
print(f"Content length: {len(r.content)}")
print("Has UPI20261115992:", b"UPI20261115992" in r.content)
print("Has 4500:", b"4500" in r.content or b"4,500" in r.content)
print(r.content.decode("utf-8", errors="ignore")[:1000])
