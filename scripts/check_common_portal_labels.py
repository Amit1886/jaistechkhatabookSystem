import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.utils.translation import trans_real

User = get_user_model()
c = Client()
u = User.objects.filter(is_superuser=True).first()
c.force_login(u)

gu_catalog = trans_real.translation('gu')
mr_catalog = trans_real.translation('mr')
hi_catalog = trans_real.translation('hi')

# List of typical UI labels found across portal headers and cards
common_labels = [
    "AI Insights", "AI Assistant", "API Access", "Accepted", "Access Policies",
    "Account", "Add Customer", "Add Invoice", "Add Product", "Add Payment",
    "All Categories", "All Invoices", "All Products", "Analytics",
    "Balance", "Bank Account", "Bill To", "Billing", "Cancel", "Category",
    "Clear Filters", "Close", "Customer", "Customers", "Daily Sales",
    "Date Range", "Delete", "Details", "Due Date", "Edit", "Email",
    "Filter by Status", "General Settings", "Help", "History", "Invoice",
    "Invoices", "Item Name", "Last 30 Days", "Monthly Report", "New Order",
    "Order Date", "Payment Method", "Payment Status", "Pending", "Phone",
    "Print", "Save Changes", "Select All", "Total Amount", "Unit Price"
]

missing_gu = []
missing_mr = []
for label in common_labels:
    if gu_catalog.gettext(label) == label:
        missing_gu.append(label)
    if mr_catalog.gettext(label) == label:
        missing_mr.append(label)

print(f"Missing in GU catalog: {len(missing_gu)} / {len(common_labels)}")
print("  Sample:", missing_gu[:10])
print(f"Missing in MR catalog: {len(missing_mr)} / {len(common_labels)}")
print("  Sample:", missing_mr[:10])

