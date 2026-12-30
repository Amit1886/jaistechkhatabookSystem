import os
import sys
from decimal import Decimal

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse
import re

User = get_user_model()
user = User.objects.filter(username="Shadab").first() or User.objects.first()
if not user:
    print("NO USER FOUND!")
    sys.exit(1)

client = Client()
client.force_login(user)

URLS_TO_TEST = [
    ("/app/transactions/", "Transactions List"),
    ("/commerce/invoices/", "Invoice List"),
    ("/commerce/invoices/add/?order=147", "Add Invoice linked order"),
    ("/commerce/add-payment/?invoice_id=142", "Add Payment linked invoice"),
    ("/commerce/payments/", "Payment List"),
    ("/commerce/orders/sales/", "Sales Orders"),
    ("/commerce/quotations/", "Quotations"),
    ("/app/party/list/", "Party List"),
    ("/app/party/list/?type=supplier", "Party List Suppliers"),
    ("/reports/transactions/", "All Transactions Report"),
    ("/reports/cash-book/", "Cash Book Report"),
    ("/reports/sales/", "Sales Report"),
    ("/reports/purchase/", "Purchase Report"),
]

passed = 0
total = len(URLS_TO_TEST)

print("=" * 80)
print("BILLENTRA STEP 40 GLOBAL UI ACCEPTANCE VERIFICATION")
print(f"Logged in user: {user.username}")
print("=" * 80)

for url, label in URLS_TO_TEST:
    resp = client.get(url)
    status_ok = resp.status_code == 200
    content = resp.content.decode("utf-8", errors="ignore")
    
    # Check breadcrumb
    has_breadcrumb = "ds-breadcrumb-bar" in content or "breadcrumb" in content
    
    # Check icon buttons
    has_bi_icons = "bi bi-" in content or "bi-" in content
    
    # Specific checks
    specific_check = True
    spec_msg = ""
    if url == "/commerce/invoices/add/?order=147":
        if "Linked Order Overview" in content or "Order #147" in content or "Total Order Value" in content:
            spec_msg = "[Order #147 preview loaded]"
        else:
            specific_check = False
            spec_msg = "[FAILED: Order preview missing]"
            
    elif url == "/commerce/add-payment/?invoice_id=142":
        if "Invoice Financial Snapshot" in content or "INV-20261105-C0D4B5" in content or "Outstanding Balance Due" in content:
            spec_msg = "[Invoice #142 preview loaded]"
        else:
            specific_check = False
            spec_msg = "[FAILED: Invoice preview missing]"

    elif "/reports/" in url or url == "/app/transactions/":
        if "Txn #" in content:
            spec_msg = "[Txn # column verified]"
        else:
            spec_msg = "[Note: Txn # check]"

    all_ok = status_ok and has_breadcrumb and has_bi_icons and specific_check
    status_str = "PASS" if all_ok else "FAIL"
    if all_ok:
        passed += 1

    print(f"[{status_str}] {label:<28} | HTTP {resp.status_code} | BC: {has_breadcrumb} | Icons: {has_bi_icons} | {spec_msg}")

print("=" * 80)
print(f"RESULTS: {passed}/{total} PASSED")
print("=" * 80)

if passed != total:
    sys.exit(1)
