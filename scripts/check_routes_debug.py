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

for route_name, args in [
    ("bank_import:bank_accounts_list", []),
    ("bank_import:connected_finance_dashboard", []),
    ("bank_import:reconciliation_statement", []),
]:
    url = reverse(route_name, args=args)
    r = c.get(url)
    print(f"{route_name} -> status {r.status_code}")
    if hasattr(r, "template_name"):
        print(f"  templates: {r.template_name}")
    if r.status_code != 200:
        print(f"  content preview: {r.content[:300]}")
