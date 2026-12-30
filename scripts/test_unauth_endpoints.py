import os, sys
from pathlib import Path
sys.path.insert(0, os.path.abspath('.'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.test import Client
from accounts.models import User

client = Client()

endpoints = [
    ('/commerce/dashboard/', 'Commerce Dashboard'),
    ('/commerce/invoices/', 'Commerce Invoices'),
    ('/crm/dashboard/', 'CRM Dashboard'),
    ('/billing/plan-management/', 'Billing Plan Management'),
    ('/pos/dashboard/', 'POS Dashboard'),
    ('/selfcheckout/', 'Selfcheckout Home'),
    ('/reports/roj-namcha/', 'Roj Namcha Report'),
    ('/wallet/dashboard/', 'Wallet Dashboard'),
    ('/portal/', 'Client Portal'),
    ('/enterprise-control/', 'Enterprise Control'),
]

print('=== UNAUTHENTICATED ENDPOINT ACCESS AUDIT ===')
for url, name in endpoints:
    try:
        resp = client.get(url, follow=False)
        loc = resp.headers.get('Location', 'N/A')
        print(f'{name:<28} | URL: {url:<28} | Code: {resp.status_code:<3} | Location: {loc}')
    except Exception as e:
        print(f'{name:<28} | URL: {url:<28} | Exception: {e}')

