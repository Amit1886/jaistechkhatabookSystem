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

# 15 portals
portals = [
    ("superadmin", "/enterprise-control/"),
    ("admin_portal", "/core-settings/center/"),
    ("enterprise_control_center", "/settings/enterprise-control/"),
    ("client_portal", "/company/branches/"),
    ("core_erp_dashboard", "/"),
    ("customer_management", "/crm/customers/"),
    ("supplier_management", "/khata/parties/?type=supplier"),
    ("vendor_management", "/store/demo/vendor/"),
    ("products_inventory", "/commerce/products/"),
    ("billing_invoices", "/commerce/invoices/"),
    ("pos_kiosk", "/pos/"),
    ("content_studio", "/content-studio/"),
    ("video_studio", "/video-studio/"),
    ("orders_payments", "/commerce/payments/"),
    ("reports_ledger", "/reports/roj-namcha/")
]

for name, url in portals:
    try:
        resp = client.get(url, follow=True)
        print(f"[{resp.status_code}] {name}: {url} -> Final URL: {resp.redirect_chain or url}")
    except Exception as e:
        print(f"[ERR] {name}: {url} -> {e}")

