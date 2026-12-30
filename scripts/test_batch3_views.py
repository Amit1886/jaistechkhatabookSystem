import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.urls import resolve

urls = [
    '/commerce/add-category/',
    '/commerce/warehouses/groups/',
    '/commerce/inventory/units/',
    '/commerce/inventory/unit-conversions/',
    '/reports/low-stock/',
    '/pos/ui/',
    '/pos/self-checkout/',
    '/portal/manage/customers/',
    '/portal/',
    '/portal/invoices/',
    '/enterprise/enterprise-dashboard-hub',
    '/store/demo/vendor/',
    '/studio/dashboard',
]

print("=== RESOLVED VIEWS ===")
for u in urls:
    try:
        m = resolve(u)
        func_name = getattr(m.func, '__name__', str(m.func))
        print(f"{u:40} -> {m.func.__module__}.{func_name}")
    except Exception as e:
        print(f"{u:40} -> ERROR: {e}")

