import os, sys
from pathlib import Path
sys.path.insert(0, os.path.abspath('.'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()
from django.test import Client

client = Client()

workflows = [
    ('Login Page', '/accounts/login/'),
    ('Dashboard View', '/commerce/dashboard/'),
    ('Invoice List', '/commerce/invoices/'),
    ('POS Dashboard', '/pos/dashboard/'),
    ('Warehouse List', '/commerce/warehouses/'),
    ('Product List', '/commerce/products/'),
    ('Ledger Vouchers', '/ledger/journal-vouchers/'),
    ('Central Wallet', '/settings/sms/'),
    ('Statutory Reports', '/reports/roj-namcha/'),
    ('Content Studio', '/studio/dashboard'),
    ('Video Studio', '/video-studio/'),
    ('Client Portal', '/portal/'),
    ('Enterprise Control', '/enterprise/'),
    ('JS i18n Catalog', '/jsi18n/'),
]

print('=== STAGING SMOKE TEST RESULTS ===')
for name, url in workflows:
    try:
        r = client.get(url, follow=False)
        loc = r.headers.get('Location', 'None')
        print(f'{name:<22} | URL: {url:<30} | Code: {r.status_code:<3} | Redirect: {loc}')
    except Exception as e:
        print(f'{name:<22} | URL: {url:<30} | ERROR: {e}')

