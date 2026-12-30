import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.urls import reverse, resolve

routes = [
    ('categories', 'commerce:add_category'),
    ('warehouse_groups', 'commerce:warehouse_group_list'),
    ('units', 'commerce:unit_list'),
    ('unit_conversions', 'commerce:unit_conversion_list'),
    ('low_stock', 'reports:low_stock'),
    ('pos_billing', 'pos-ui'),
    ('self_checkout', 'selfcheckout:kiosk'),
    ('portal_manage_customers', 'portal:manage_customers'),
    ('client_portal_home', 'portal:home'),
    ('client_portal_invoices', 'portal:invoice_list'),
    ('ecc_dashboard', 'enterprise_control_center:dashboard_hub'),
    ('content_studio_dashboard', 'content_studio:dashboard'),
]

print("=== REVERSED URLS ===")
for name, r in routes:
    try:
        url = reverse(r)
        print(f"{name:25} -> {url}")
    except Exception as e:
        print(f"{name:25} -> ERROR: {e}")

