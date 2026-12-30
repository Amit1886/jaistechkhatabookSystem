import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

pages_to_check = [
    ("commerce/add_category.html", "1. /commerce/add-category/"),
    ("commerce/warehouse_group_list.html", "2. /commerce/warehouses/groups/"),
    ("commerce/unit_list.html", "3. /commerce/inventory/units/"),
    ("commerce/unit_conversion_list.html", "4. /commerce/inventory/unit-conversions/"),
    ("accounts/business_snapshot.html", "5. /accounts/business-snapshot/"),
    ("khataapp/party_list.html", "6-8. /app/party/list/"),
    ("portal/manage_list.html", "9. /portal/manage/customers/"),
    ("crm/dashboard.html", "10. /crm/dashboard/"),
    ("crm/deals_list.html", "11. /crm/deals/"),
    ("crm/calls_list.html", "12. /crm/calls/"),
    ("crm/followups_list.html", "13. /crm/followups/"),
    ("bank_import/bank_opening_balances.html", "14. /automation/bank-import/opening-balances/"),
    ("khataapp/agent_list.html", "15. /app/agents/manage/"),
    ("commerce/whatsapp_order_inbox.html", "16. /commerce/whatsapp/inbox/"),
    ("sms_center/dashboard.html", "17. /settings/sms/"),
    ("voice/dashboard.html", "18. /ai-tools/voice/"),
    ("khataapp/transaction_list.html", "19. /app/transactions/"),
    ("company/profile.html", "20. /company/profile/"),
    ("company/payment_gateways/list.html", "21. /company/payment-gateways/"),
    ("company/branches.html", "22. /company/branches/"),
    ("company/users.html", "23. /company/users/"),
    ("company/roles.html", "24. /company/roles/"),
    ("company/communication_hub.html", "25. /company/communication/"),
    ("company/reports.html", "26. /company/reports/"),
]

template_dirs = [
    os.path.join(BASE_DIR, "templates"),
    os.path.join(BASE_DIR, "core", "templates"),
]

for t_rel, label in pages_to_check:
    found = None
    for td in template_dirs:
        p = os.path.join(td, t_rel)
        if os.path.exists(p):
            found = p
            break
    if not found:
        # Search all subdirectories
        for root, dirs, files in os.walk(BASE_DIR):
            if "templates" in root:
                p = os.path.join(root, t_rel.replace('/', os.sep))
                if os.path.exists(p):
                    found = p
                    break
    if found:
        with open(found, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        has_grid = "ds-kpi-grid" in content
        has_card = "ds-kpi-card" in content
        card_count = content.count("ds-kpi-card")
        print(f"{label} -> FOUND: {found} | ds-kpi-grid: {has_grid} | ds-kpi-card: {has_card} (count: {card_count})")
    else:
        print(f"{label} -> NOT FOUND ({t_rel})")
