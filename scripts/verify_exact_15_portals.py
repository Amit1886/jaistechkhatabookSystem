import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model

User = get_user_model()
client = Client()
user = User.objects.filter(is_superuser=True).first()
client.force_login(user)

portal_routes = [
    ("1. Superadmin", "/superadmin/"),
    ("2. Admin Portal (Settings Center)", "/settings/center/"),
    ("3. Enterprise Control Center (ECC)", "/enterprise/enterprise-dashboard-hub"),
    ("4. Client Portal (Customer Management)", "/portal/manage/customers/"),
    ("5. Core ERP Dashboard", "/"),
    ("6. Customer Management", "/crm/customers/"),
    ("7. Supplier Management (Parties Filtered)", "/app/party/list/?type=supplier"),
    ("8. Vendor Management (Storefront)", "/store/demo/vendor/"),
    ("9. Products & Inventory", "/commerce/products/"),
    ("10. Billing & Invoices", "/commerce/invoices/"),
    ("11. POS & Kiosk", "/pos/"),
    ("12. Content Studio", "/studio/dashboard"),
    ("13. Video Studio", "/video-studio/"),
    ("14. Orders & Payments", "/commerce/payments/"),
    ("15. Reports & Ledger (Roj Namcha)", "/reports/roj-namcha/")
]

print("=== VERIFYING EXACT 15 PORTALS ROUTES ===")
for name, url in portal_routes:
    resp = client.get(url, follow=True)
    final_url = resp.redirect_chain[-1][0] if resp.redirect_chain else url
    print(f"[{resp.status_code}] {name:40} | Route: {url:35} | Final: {final_url}")
