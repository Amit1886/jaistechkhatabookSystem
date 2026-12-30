import os, sys
from pathlib import Path
sys.path.insert(0, os.path.abspath('.'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()
from django.urls import resolve
from django.test import Client

client = Client()

endpoints = [
    ('/products/', 'Products Root Alias'),
    ('/commerce/products/', 'Commerce Products Canonical'),
    ('/warehouses/', 'Warehouses Root Alias'),
    ('/commerce/warehouses/', 'Commerce Warehouses Canonical'),
    ('/settings/sms/recharge/', 'SMS Recharge Direct Alias'),
    ('/settings/sms/recharge/checkout/', 'SMS Recharge Checkout Canonical'),
]

print('=== ALIAS ROUTE VERIFICATION ===')
for url, label in endpoints:
    try:
        r = resolve(url)
        func_name = getattr(r.func, '__name__', str(r.func))
        resp = client.get(url, follow=False)
        loc = resp.headers.get('Location', 'N/A')
        print(f'{label:<32} | {url:<32} | Func: {func_name:<20} | Code: {resp.status_code:<3} | Loc: {loc}')
    except Exception as e:
        print(f'{label:<32} | {url:<32} | ERROR: {e}')

