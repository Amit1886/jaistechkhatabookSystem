import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model

User = get_user_model()
user = User.objects.get(username="Shadab")

client = Client()
client.force_login(user)

routes = [
    ("Dashboard", "/analytics/dashboard/?preset=this_year"),
    ("Sales", "/analytics/sales/?preset=this_year"),
    ("Purchases", "/analytics/purchases/?preset=this_year"),
    ("Inventory", "/analytics/inventory/?preset=this_year"),
    ("Profitability", "/analytics/profitability/?preset=this_year"),
    ("Expenses", "/analytics/expenses/?preset=this_year"),
    ("Profit & Loss", "/analytics/profit-loss/?preset=this_year"),
    ("Cash Flow", "/analytics/cash-flow/?preset=this_year"),
    ("Stock Alerts", "/analytics/stock-alerts/?preset=this_year"),
    ("AI Business Advisor", "/analytics/business-advisor/?preset=this_year"),
    ("API Summary", "/analytics/api/dashboard-summary/?preset=this_year"),
    ("Export Sales CSV", "/analytics/export/sales/?preset=this_year"),
    ("Export Inventory CSV", "/analytics/export/inventory/?preset=this_year"),
]

print("=" * 70)
print("TESTING ALL BUSINESS ANALYTICS ENDPOINTS VIA DJANGO TEST CLIENT")
print("=" * 70)

all_ok = True
for name, url in routes:
    res = client.get(url)
    status = res.status_code
    content_len = len(res.content)
    if status == 200:
        print(f"  [200 OK] {name:22} | URL: {url:45} | Size: {content_len} bytes")
    else:
        print(f"  [ERROR {status}] {name:22} | URL: {url:45}")
        all_ok = False

if all_ok:
    print("\nALL 13 BUSINESS ANALYTICS WEB VIEWS & APIS RETURNED HTTP 200 OK!")
else:
    print("\nSOME ROUTES FAILED.")
    sys.exit(1)
