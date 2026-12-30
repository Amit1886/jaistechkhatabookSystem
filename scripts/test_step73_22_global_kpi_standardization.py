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

from django.test import Client
from django.contrib.auth import get_user_model

User = get_user_model()
user = User.objects.filter(is_superuser=True).first() or User.objects.first()

print(f"Testing with user: {user.username} (id={user.id})")

client = Client()
client.force_login(user)

test_urls = [
    ("1. Commerce Add Category", "/commerce/add-category/"),
    ("2. Warehouse Groups", "/commerce/warehouses/groups/"),
    ("3. Inventory Units", "/commerce/inventory/units/"),
    ("4. Unit Conversions", "/commerce/inventory/unit-conversions/"),
    ("5. Business Snapshot", "/accounts/business-snapshot/"),
    ("6. Party List (Base)", "/app/party/list/"),
    ("7. Party List (Customer)", "/app/party/list/?type=customer"),
    ("8. Party List (Supplier)", "/app/party/list/?type=supplier"),
    ("9. Portal Manage Customers", "/portal/manage/customers/"),
    ("10. CRM Dashboard", "/crm/dashboard/"),
    ("11. CRM Deals", "/crm/deals/"),
    ("12. CRM Calls", "/crm/calls/"),
    ("13. CRM Followups", "/crm/followups/"),
    ("14. Bank Import Opening Balances", "/automation/bank-import/opening-balances/"),
    ("15. Field Agents Manage", "/app/agents/manage/"),
    ("16. WhatsApp Order Inbox", "/commerce/whatsapp/inbox/"),
    ("17. SMS Center Settings", "/settings/sms/"),
    ("18. Voice AI Accounting", "/ai-tools/voice/"),
    ("19. Khata Transactions", "/app/transactions/"),
    ("20. Company Profile", "/company/profile/"),
    ("21. Company Payment Gateways", "/company/payment-gateways/"),
    ("22. Company Branches", "/company/branches/"),
    ("23. Company Users", "/company/users/"),
    ("24. Company Roles", "/company/roles/"),
    ("25. Company Communication", "/company/communication/"),
    ("26. Company Reports", "/company/reports/"),
    ("27. Customer Detail (Khata)", "/app/khata/customers/3/"),
]

passed = 0
failed = 0

print("=" * 80)
print(f"{'#':<3} | {'PAGE NAME':<30} | {'STATUS':<6} | {'GRID':<5} | {'CARDS':<5} | {'RESULT':<6}")
print("=" * 80)

for idx, (label, url) in enumerate(test_urls, 1):
    try:
        resp = client.get(url, follow=True)
        content = resp.content.decode("utf-8", errors="ignore")
        has_grid = "ds-kpi-grid" in content
        card_count = content.count("ds-kpi-card")
        
        status_code = resp.status_code
        ok = (status_code == 200) and has_grid and (card_count >= 4)
        if ok:
            passed += 1
            res_str = "PASS"
        else:
            failed += 1
            res_str = "FAIL"
            
        print(f"{idx:<3} | {label:<30} | {status_code:<6} | {str(has_grid):<5} | {card_count:<5} | {res_str:<6}")
    except Exception as e:
        failed += 1
        print(f"{idx:<3} | {label:<30} | ERROR: {e}")

print("=" * 80)
print(f"SUMMARY: {passed} PASSED, {failed} FAILED out of {len(test_urls)} PAGES")
print("=" * 80)
