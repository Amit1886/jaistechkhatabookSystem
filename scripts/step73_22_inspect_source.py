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
import portal.views
import crm.views
import commerce.views

print("--- portal.views.manage_customers ---")
try:
    print("".join(inspect.getsourcelines(portal.views.manage_customers)[0][:30]))
except Exception as e:
    print(e)

print("--- crm.views.CRMDashboardView ---")
try:
    print("".join(inspect.getsourcelines(crm.views.CRMDashboardView)[0][:20]))
except Exception as e:
    print(e)

print("--- crm.views.DealListView ---")
try:
    print("".join(inspect.getsourcelines(crm.views.DealListView)[0][:20]))
except Exception as e:
    print(e)

print("--- crm.views.CallsListView ---")
try:
    print("".join(inspect.getsourcelines(crm.views.CallsListView)[0][:20]))
except Exception as e:
    print(e)

print("--- crm.views.FollowUpsListView ---")
try:
    print("".join(inspect.getsourcelines(crm.views.FollowUpsListView)[0][:20]))
except Exception as e:
    print(e)

print("--- commerce.views.whatsapp_order_inbox ---")
try:
    print("".join(inspect.getsourcelines(commerce.views.whatsapp_order_inbox)[0][:30]))
except Exception as e:
    print(e)
