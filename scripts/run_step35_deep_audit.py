import os, sys, datetime
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import resolve

User = get_user_model()
admin_user = User.objects.filter(is_superuser=True, is_active=True).first()

client = Client()
client.force_login(admin_user)

modules_to_audit = [
    # 1. Dashboard
    ("Dashboard", "/accounts/dashboard/"),
    ("Business Snapshot", "/accounts/business-snapshot/"),
    ("Edit Profile", "/accounts/dashboard/edit/"),

    # 2. CRM
    ("CRM Dashboard", "/crm/dashboard/"),
    ("CRM Customer List", "/crm/customers/"),
    ("CRM Customer Create", "/crm/customers/create/"),
    ("CRM Deals", "/crm/deals/"),
    ("CRM Followups", "/crm/followups/"),

    # 3. Products and Inventory
    ("Products List", "/commerce/products/"),
    ("Product Add", "/commerce/product/add/"),
    ("Add Category", "/commerce/add-category/"),
    ("Bulk Upload Products", "/commerce/products/bulk-upload/"),

    # 4. Material Centres (Warehouses)
    ("Warehouses List", "/commerce/warehouses/"),
    ("Warehouse New", "/commerce/warehouses/new/"),
    ("Warehouse Groups", "/commerce/warehouses/groups/"),

    # 5. Units and Unit Conversion
    ("Inventory Units", "/commerce/inventory/units/"),
    ("Unit Conversions", "/commerce/inventory/unit-conversions/"),
    ("Unit Conversion New", "/commerce/inventory/unit-conversions/new/"),

    # 6. Transactions and Ledger
    ("Transactions List", "/app/transactions/"),
    ("General Ledger", "/accounts/ledger/"),
    ("Ledger UI", "/accounts/ledger/ui/"),

    # 7. Journal Vouchers & Stock Transfers
    ("Journal Vouchers List", "/ledger/journal-vouchers/"),
    ("Journal Voucher New", "/ledger/journal-vouchers/new/"),
    ("Stock Transfers List", "/ledger/stock-transfers/"),
    ("Stock Transfer New", "/ledger/stock-transfers/new/"),

    # 8. Sales Orders, Invoices & Quotations
    ("Sales Orders List", "/commerce/orders/sales/"),
    ("Sales Voucher Entry", "/commerce/sales/voucher/entry/"),
    ("Quotations List", "/commerce/quotations/"),
    ("Invoices List", "/commerce/invoices/"),
    ("Add Invoice", "/commerce/invoices/add/"),

    # 9. Payments
    ("Payments List", "/commerce/payments/"),
    ("Add Payment", "/commerce/add-payment/"),

    # 10. Parties, Customers and Suppliers
    ("Party List (All)", "/app/party/list/"),
    ("Customer List", "/app/party/list/?type=customer"),
    ("Supplier List", "/app/party/list/?type=supplier"),
    ("Add Party", "/app/party/add/"),

    # 11. Khata and Reminders
    ("Credit Scores", "/app/khata/credit-scores/"),
    ("Reminder Logs", "/app/khata/reminders/logs/"),
    ("Reminder Settings", "/app/khata/reminders/settings/"),

    # 12. Billing and Wallet
    ("Central Wallet", "/billing/wallet/"),
    ("Billing History", "/billing/history/"),
    ("Billing Users", "/billing/users/"),
    ("Plan Management", "/billing/plan-management/"),

    # 13. Reports and Analytics
    ("All Transactions Report", "/reports/transactions/"),
    ("Cash Book", "/reports/cash-book/"),
    ("Day Book", "/reports/day-book/"),
    ("Trial Balance", "/reports/erp/trial-balance/"),
    ("Profit & Loss", "/reports/profit-loss/"),
    ("Stock Summary", "/reports/stock-summary/"),
    ("Sales Report", "/reports/sales/"),
    ("Purchase Report", "/reports/purchase/"),
    ("GST Report", "/reports/gst-report/"),
    ("Retail Intelligence", "/reports/retail-intelligence/"),

    # 14. Digital Cards
    ("Digital Cards List", "/digital-cards/"),

    # 15. AI and Smart BI
    ("AI Reorder Plan", "/commerce/ai/reorder-plan/"),
    ("Supplier PO AI", "/commerce/ai/supplier-po/"),
    ("Business Health BI", "/smart-bi/business-health/"),

    # 16. Accounts and Expenses
    ("Expenses List", "/accounts/expenses/"),
    ("Create Expense", "/accounts/expenses/create/"),
    ("Loyalty Dashboard", "/accounts/loyalty/"),

    # 17. Settings and SMS
    ("SMS Center Dashboard", "/settings/sms/"),
    ("SMS Recharge Confirm", "/settings/sms/recharge/confirm/"),
]

print(f"{'Module / Page':<32} | {'URL':<40} | {'Status':<6} | {'CRM DS':<7} | {'Icons':<6} | {'Clickable'}")
print("-" * 105)

for title, url in modules_to_audit:
    try:
        resp = client.get(url)
        status = resp.status_code
        html = resp.content.decode("utf-8", errors="ignore") if status == 200 else ""
        
        # Check CRM design tokens
        has_crm = "ds-page" in html or "crm-page" in html or "unified-" in html
        has_icons = "bi bi-" in html
        has_links = "<a " in html

        crm_mark = "YES" if has_crm else ("REDIRECT" if status in (301, 302) else "NO")
        icon_mark = "YES" if has_icons else ("—" if status in (301, 302) else "NO")
        link_mark = "YES" if has_links else ("—" if status in (301, 302) else "NO")

        print(f"{title:<32} | {url:<40} | {status:<6} | {crm_mark:<7} | {icon_mark:<6} | {link_mark}")
    except Exception as e:
        print(f"{title:<32} | {url:<40} | {'ERR':<6} | NO      | NO     | Error: {e}")
