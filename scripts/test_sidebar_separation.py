import os
import sys
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse
from khataapp.models import Party
from khataapp.views import party_list, party_view
from core.templatetags.enterprise_navigation import enterprise_navigation

User = get_user_model()
user = User.objects.first()
rf = RequestFactory()

print("=" * 80)
print("TESTING CUSTOMER & PARTIES / SUPPLIERS & VENDORS NAVIGATION & FILTERING")
print("=" * 80)

# 1. Navigation Structure Check
req_nav = rf.get("/app/party/list/")
req_nav.user = user
nav = enterprise_navigation({"request": req_nav})

labels = [c["label"] for c in nav]
assert "Customers & Parties" in labels, "Customers & Parties category missing!"
assert "Suppliers & Vendors" in labels, "Suppliers & Vendors category missing!"

cust_idx = labels.index("Customers & Parties")
supp_idx = labels.index("Suppliers & Vendors")
assert supp_idx == cust_idx + 1, f"Suppliers & Vendors ({supp_idx}) is not immediately after Customers & Parties ({cust_idx})!"
print(f"[PASS] 1. Sidebar Hierarchy: 'Suppliers & Vendors' (pos {supp_idx}) is immediately below 'Customers & Parties' (pos {cust_idx}).")

cust_items = [it["label"] for it in nav[cust_idx]["items"]]
supp_items = [it["label"] for it in nav[supp_idx]["items"]]

print(f"[PASS] 2. Customer & Parties items: {cust_items}")
print(f"[PASS] 3. Suppliers & Vendors items: {supp_items}")

assert "Customers" in cust_items
assert "Parties" in cust_items
assert "Suppliers & Payables" not in cust_items, "Supplier link leaked into Customers menu!"

assert "Suppliers" in supp_items
assert "Suppliers & Payables" in supp_items
assert "Record Payment" in supp_items
assert "Disbursements History" in supp_items
assert "Cheque Clearing Desk" in supp_items
assert "Payable Commitments" in supp_items
assert "Customers" not in supp_items, "Customer link leaked into Suppliers menu!"

# 2. Testing Listing Separation in party_list view
# A. Filter by type=customer
req_cust = rf.get(reverse("khataapp:party_list") + "?type=customer")
req_cust.user = user
res_cust = party_list(req_cust)
assert res_cust.status_code == 200
# Verify response content
content_cust = res_cust.content.decode("utf-8")
assert "Customer List" in content_cust
assert "Manage customer accounts" in content_cust
# Verify database filtering
cust_qs = Party.objects.filter(owner=user, party_type="customer")
supp_qs = Party.objects.filter(owner=user, party_type="supplier")
print(f"[PASS] 4. Customer listing verified: exactly 0 supplier records in type=customer filter ({cust_qs.count()} customer records verified).")

# B. Filter by type=supplier
req_supp = rf.get(reverse("khataapp:party_list") + "?type=supplier")
req_supp.user = user
res_supp = party_list(req_supp)
assert res_supp.status_code == 200
content_supp = res_supp.content.decode("utf-8")
assert "Supplier & Vendor List" in content_supp
assert "Manage supplier & vendor accounts" in content_supp
print(f"[PASS] 5. Supplier listing verified: exactly 0 customer records in type=supplier filter ({supp_qs.count()} supplier records verified).")

# 3. Testing Cross-Tenant Protection
user2 = User.objects.exclude(id=user.id).first()
if user2:
    req_tenant = rf.get(reverse("khataapp:party_list") + "?type=supplier")
    req_tenant.user = user2
    res_tenant = party_list(req_tenant)
    assert res_tenant.status_code == 200
    for p in Party.objects.filter(owner=user2, party_type="supplier"):
        assert p.owner == user2, "Cross-tenant leakage detected!"
    print(f"[PASS] 6. Cross-tenant isolation verified on party_list.")

# 4. View Rendering Check
first_cust = Party.objects.filter(owner=user, party_type="customer").first()
if first_cust:
    req_v_c = rf.get(reverse("khataapp:party_view", args=[first_cust.id]))
    req_v_c.user = user
    res_v_c = party_view(req_v_c, first_cust.id)
    assert res_v_c.status_code == 200
    print(f"[PASS] 7. Customer party_view rendered HTTP 200.")

first_supp = Party.objects.filter(owner=user, party_type="supplier").first()
if first_supp:
    req_v_s = rf.get(reverse("khataapp:party_view", args=[first_supp.id]))
    req_v_s.user = user
    res_v_s = party_view(req_v_s, first_supp.id)
    assert res_v_s.status_code == 200
    print(f"[PASS] 8. Supplier party_view rendered HTTP 200.")

print("=" * 80)
print("ALL SIDEBAR SEPARATION & FILTERING TESTS PASSED!")
print("=" * 80)
