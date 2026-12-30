import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DESKTOP_MODE", "0")
os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "0")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from khataapp.models import Party, Transaction

User = get_user_model()
user = User.objects.get(id=1)  # Shadab, superuser and owner of party 3
other_user = User.objects.exclude(id=1).first()

print("=" * 80)
print("STEP 73.23: KHATA CUSTOMER DETAIL KPI SUITE")
print("=" * 80)

# Check customer 3
party_3 = Party.objects.filter(id=3, owner=user).first()
if not party_3:
    print("FATAL: Customer 3 not found for owner Shadab")
    sys.exit(1)

txns_qs = party_3.transactions.filter(is_deleted=False)
expected_txns = txns_qs.count()
from decimal import Decimal
from django.db.models import Sum
expected_credit = txns_qs.filter(txn_type="credit").aggregate(s=Sum("amount"))["s"] or Decimal("0.00")
expected_debit = txns_qs.filter(txn_type="debit").aggregate(s=Sum("amount"))["s"] or Decimal("0.00")
expected_bal = expected_credit - expected_debit

print(f"Customer 3: Name='{party_3.name}', Type='{party_3.party_type}'")
print(f"DB Expected KPIs: Txns={expected_txns}, Credit={expected_credit}, Debit={expected_debit}, Balance={expected_bal}")

client = Client()
client.force_login(user)

resp = client.get("/app/khata/customers/3/", follow=True)
content = resp.content.decode("utf-8", errors="ignore")

checks = []

# 1. HTTP 200
checks.append(("1. HTTP Status 200 on /app/khata/customers/3/", resp.status_code == 200))

# 2. ds-kpi-grid present
checks.append(("2. Grid container .ds-kpi-grid present", "ds-kpi-grid" in content))

# 3. Exactly 4 horizontal KPI cards in ds-kpi-grid
import re
grid_match = re.search(r'<div class="ds-kpi-grid[^"]*">(.*?)</div>\s*<div class="unified-body">', content, re.DOTALL)
if grid_match:
    grid_content = grid_match.group(1)
    card_count = len(re.findall(r'<div class="[^"]*ds-kpi-card\b', grid_content))
else:
    card_count = len(re.findall(r'<div class="[^"]*ds-kpi-card\b', content))
checks.append(("3. Exactly 4 horizontal KPI cards in ds-kpi-grid", card_count == 4))

# 4. Total Transactions card
checks.append(("4. Card 1 'TOTAL TRANSACTIONS' present", "TOTAL TRANSACTIONS" in content and "ds-kpi-card--primary" in content))

# 5. Total Jama / Credit card
checks.append(("5. Card 2 'TOTAL JAMA / CREDIT' present", "TOTAL JAMA / CREDIT" in content and "ds-kpi-card--success" in content))

# 6. Total Udhar / Debit card
checks.append(("6. Card 3 'TOTAL UDHAR / DEBIT' present", "TOTAL UDHAR / DEBIT" in content and "ds-kpi-card--danger" in content))

# 7. Current Closing Balance card
checks.append(("7. Card 4 'CURRENT CLOSING BALANCE' present", "CURRENT CLOSING BALANCE" in content and "ds-kpi-card--indigo" in content))

# 8. Rendered values match DB calculations
formatted_credit = f"{expected_credit:.2f}"
formatted_bal = f"{expected_bal:.2f}"
checks.append(("8. Formatted values match database calculations", (str(expected_txns) in content) and (formatted_credit in content) and (formatted_bal in content)))

# 9. Invalid customer returns 404
resp_404 = client.get("/app/khata/customers/999999/")
checks.append(("9. Invalid customer ID returns HTTP 404", resp_404.status_code == 404))

# 10. Supplier ID returns 404 (customer-only route)
supplier = Party.objects.filter(owner=user, party_type="supplier").first()
if supplier:
    resp_supplier = client.get(f"/app/khata/customers/{supplier.id}/")
    checks.append(("10. Supplier ID in customer route returns HTTP 404", resp_supplier.status_code == 404))
else:
    checks.append(("10. Supplier isolation check (skipped, no supplier found)", True))

# 11. Cross-tenant isolation (other user cannot access party 3)
if other_user:
    other_client = Client()
    other_client.force_login(other_user)
    resp_other = other_client.get("/app/khata/customers/3/")
    checks.append(("11. Cross-tenant request returns HTTP 404", resp_other.status_code == 404))
else:
    checks.append(("11. Cross-tenant check (no secondary user)", True))

# Print results
all_passed = True
for label, passed in checks:
    res = "PASS" if passed else "FAIL"
    if not passed:
        all_passed = False
    print(f"[{res}] {label}")

print("=" * 80)
if all_passed:
    print("ALL STEP 73.23 CUSTOMER DETAIL KPI CHECKS PASSED SUCCESSFULLY!")
else:
    print("SOME STEP 73.23 CHECKS FAILED!")
    sys.exit(1)
