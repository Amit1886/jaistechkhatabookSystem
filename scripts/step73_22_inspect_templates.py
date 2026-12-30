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
import commerce.inbox_views

print("portal._manage_list source:")
try:
    print("".join(inspect.getsourcelines(portal.views._manage_list)[0][-25:]))
except Exception as e:
    print(e)

print("crm.CRMDashboardView.get:")
try:
    print("".join(inspect.getsourcelines(crm.views.CRMDashboardView.get)[0][-25:]))
except Exception as e:
    print(e)

print("crm.DealListView.get:")
try:
    print("".join(inspect.getsourcelines(crm.views.DealListView.get)[0][-25:]))
except Exception as e:
    print(e)

print("crm.CallsListView.get:")
try:
    print("".join(inspect.getsourcelines(crm.views.CallsListView.get)[0][-25:]))
except Exception as e:
    print(e)

print("crm.FollowUpsListView.get:")
try:
    print("".join(inspect.getsourcelines(crm.views.FollowUpsListView.get)[0][-25:]))
except Exception as e:
    print(e)

print("commerce.inbox_views.whatsapp_order_inbox:")
try:
    print("".join(inspect.getsourcelines(commerce.inbox_views.whatsapp_order_inbox)[0][-25:]))
except Exception as e:
    print(e)
