import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.urls import reverse

routes_to_check = [
    ("superadmin / admin", ["admin:index"]),
    ("ecc", ["enterprise_control_center:dashboard_hub", "enterprise_control:enterprise_dashboard", "enterprise_control:dashboard"]),
    ("settings", ["core_settings:dashboard", "core_settings:settings_center"]),
    ("portal", ["portal:manage_customers", "portal:customer_portal"]),
    ("parties", ["khataapp:party_list", "khataapp:customer_list", "khataapp:supplier_list"]),
    ("content_studio", ["content_studio:dashboard", "content_studio:brand_list"]),
]

for group, names in routes_to_check:
    print(f"\nGroup: {group}")
    for name in names:
        try:
            url = reverse(name)
            print(f"  {name} -> {url}")
        except Exception as e:
            print(f"  {name} -> ERR: {e}")

