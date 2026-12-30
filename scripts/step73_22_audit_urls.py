import os
import sys

# Ensure current directory is in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DESKTOP_MODE", "0")
os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "0")
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')

import django
django.setup()

from django.urls import resolve

urls_to_test = [
    '/commerce/add-category/',
    '/commerce/warehouses/groups/',
    '/commerce/inventory/units/',
    '/commerce/inventory/unit-conversions/',
    '/accounts/business-snapshot/',
    '/app/party/list/',
    '/app/party/list/?type=customer',
    '/app/party/list/?type=supplier',
    '/portal/manage/customers/',
    '/crm/dashboard/',
    '/crm/deals/',
    '/crm/calls/',
    '/crm/followups/',
    '/automation/bank-import/opening-balances/',
    '/app/agents/manage/',
    '/commerce/whatsapp/inbox/',
    '/settings/sms/',
    '/ai-tools/voice/',
    '/app/transactions/',
    '/company/profile/',
    '/company/payment-gateways/',
    '/company/branches/',
    '/company/users/',
    '/company/roles/',
    '/company/communication/',
    '/company/reports/',
]

for u in urls_to_test:
    path_only = u.split('?')[0]
    try:
        match = resolve(path_only)
        view_func = match.func
        view_name = getattr(view_func, '__name__', view_func.__class__.__name__)
        view_module = getattr(view_func, '__module__', '')
        print(f"{u} | {match.namespace}:{match.url_name} | {view_module}.{view_name}")
    except Exception as e:
        print(f"{u} | ERROR: {e}")
