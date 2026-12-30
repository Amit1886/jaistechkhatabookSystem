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

from django.template.loader import get_template

templates_to_test = [
    "commerce/add_category.html",
    "commerce/warehouse_group_list.html",
    "commerce/unit_list.html",
    "commerce/unit_conversion_list.html",
    "accounts/business_snapshot.html",
    "khataapp/party_list.html",
    "portal/manage_list.html",
    "crm/dashboard.html",
    "crm/deals_list.html",
    "crm/calls_list.html",
    "crm/followups_list.html",
    "bank_import/bank_opening_balances.html",
    "khataapp/agent_list.html",
    "commerce/whatsapp_order_inbox.html",
    "sms_center/dashboard.html",
    "voice/dashboard.html",
    "khataapp/transaction_list.html",
    "company/profile.html",
    "company/payment_gateways/list.html",
    "company/branches.html",
    "company/users.html",
    "company/roles.html",
    "company/communication_hub.html",
    "company/reports.html",
]

for t_name in templates_to_test:
    try:
        t = get_template(t_name)
        origin = getattr(t, 'origin', None)
        origin_name = getattr(origin, 'name', str(t))
        print(f"{t_name} -> LOADED: {origin_name}")
    except Exception as e:
        print(f"{t_name} -> ERROR: {e}")
