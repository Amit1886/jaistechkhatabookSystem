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

from django.urls import resolve

missing_urls = [
    '/portal/manage/customers/',
    '/crm/dashboard/',
    '/crm/deals/',
    '/crm/calls/',
    '/crm/followups/',
    '/commerce/whatsapp/inbox/',
]

for u in missing_urls:
    match = resolve(u)
    func = match.func
    # Check if CBV
    if hasattr(func, 'view_class'):
        cls = func.view_class
        print(f"{u} -> CBV: {cls.__module__}.{cls.__name__}, template_name={getattr(cls, 'template_name', None)}")
    else:
        # Check closures or inner func
        closure_cells = getattr(func, '__closure__', None)
        print(f"{u} -> FBV: {func.__module__}.{getattr(func, '__name__', '')}")
