import os, sys
from pathlib import Path
sys.path.insert(0, os.path.abspath('.'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.urls import resolve

paths = [
    '/pos/self-checkout/',
    '/api/v1/users/wallet-ledger/',
    '/settings/sms/recharge/',
    '/api/v1/platform/core/procurement-requests/',
    '/api/ledger-accounts/',
    '/api/v1/platform/core/warehouses/',
    '/api/products/',
    '/studio/dashboard',
    '/video-studio/',
    '/store/',
    '/portal/',
    '/enterprise/',
    '/crm/dashboard/',
    '/commerce/dashboard/',
    '/billing/plan-management/'
]

print('=== VIEW RESOLUTION EVIDENCE ===')
for p in paths:
    try:
        r = resolve(p)
        func_name = getattr(r.func, '__name__', str(r.func))
        print(f'{p:<45} -> View: {func_name:<25} (Namespace: {r.namespace})')
    except Exception as e:
        print(f'{p:<45} -> ERROR: {e}')

