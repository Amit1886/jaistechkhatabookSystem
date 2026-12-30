import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DESKTOP_MODE", "0")
os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "0")
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')

import django
django.setup()

import inspect
from django.urls import resolve

urls_to_test = [
    '/commerce/add-category/',
    '/commerce/warehouses/groups/',
    '/commerce/inventory/units/',
    '/commerce/inventory/unit-conversions/',
    '/accounts/business-snapshot/',
    '/app/party/list/',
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
    try:
        match = resolve(u)
        func = match.func
        source_file = inspect.getsourcefile(func)
        try:
            source_lines, start_line = inspect.getsourcelines(func)
            source_text = "".join(source_lines)
            # Find template_name or render(request, '...')
            import re
            templates = re.findall(r"['\"]([^'\"]+\.html)['\"]", source_text)
            print(f"URL: {u} -> Func: {func.__module__}.{getattr(func, '__name__', '')} | Source: {source_file}:{start_line} | Templates: {templates}")
        except Exception as ex:
            print(f"URL: {u} -> Func: {func.__module__} | Source: {source_file} | Lines err: {ex}")
    except Exception as e:
        print(f"URL: {u} -> ERROR: {e}")
