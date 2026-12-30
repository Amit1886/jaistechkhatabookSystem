import os
import django

os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model

User = get_user_model()
client = Client()

user = User.objects.filter(username__icontains='shadab').first()
if not user:
    user = User.objects.filter(is_superuser=True).first()

if user:
    client.force_login(user)
    print(f"Logged in as: {user.username}")

endpoints = [
    # Category A: Transactions, Billing and Sales
    ('/app/transactions/', 'Category A - Transactions'),
    ('/commerce/invoices/', 'Category A - Invoices'),
    ('/commerce/payments/', 'Category A - Payments'),
    ('/commerce/orders/sales/', 'Category A - Sales Orders'),
    ('/commerce/quotations/', 'Category A - Quotations'),
    ('/commerce/sales/voucher/list/', 'Category A - Voucher List (Reference)'),
    
    # Category B: Products and Inventory
    ('/commerce/products/', 'Category B - Products'),
    ('/commerce/add-category/', 'Category B - Categories'),
    ('/commerce/warehouses/', 'Category B - Warehouses'),
    ('/commerce/warehouses/groups/', 'Category B - Warehouse Groups'),
    ('/commerce/inventory/units/', 'Category B - Units'),
    ('/commerce/inventory/unit-conversions/', 'Category B - Unit Conversions'),
    ('/ledger/stock-transfers/', 'Category B - Stock Transfers'),
    ('/reports/low-stock/', 'Category B - Low Stock'),

    # Category C: Parties and Customers
    ('/app/party/list/', 'Category C - Party List (All)'),
    ('/app/party/list/?type=customer', 'Category C - Customers'),
    ('/app/party/list/?type=supplier', 'Category C - Suppliers'),

    # Category D: Reports
    ('/reports/transactions/', 'Category D - All Transactions Report'),
    ('/reports/cash-book/', 'Category D - Cash Book Report'),
    ('/reports/day-book/', 'Category D - Day Book Report'),
    ('/reports/sales/', 'Category D - Sales Report'),
    ('/reports/purchase/', 'Category D - Purchase Report'),
    ('/reports/stock-summary/', 'Category D - Stock Summary Report'),
    ('/reports/voucher-report/', 'Category D - Voucher Report'),
    ('/reports/outstanding/', 'Category D - Outstanding Report'),
    ('/reports/party-ledger/', 'Category D - Party Ledger Report'),
    ('/reports/quotations/', 'Category D - Quotation Report'),
    ('/reports/checklists/', 'Category D - Checklist Report'),
    ('/reports/queries/', 'Category D - Queries Report'),
]

passed = 0
failed = 0

for url, label in endpoints:
    resp = client.get(url, follow=True)
    status = resp.status_code
    content = resp.content.decode('utf-8', errors='ignore')
    has_icon_pattern = ('action-icon-group' in content) or ('action-icon-btn' in content) or ('bi-eye' in content)
    print(f"[{status}] {label} -> {url} (action-icon present: {has_icon_pattern})")
    if status == 200:
        passed += 1
    else:
        failed += 1

print(f"\nFinal Endpoint Acceptance: {passed}/{len(endpoints)} HTTP 200 OK, {failed} failed.")
