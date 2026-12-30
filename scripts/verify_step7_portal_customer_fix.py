import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory, Client
from django.contrib.auth import get_user_model
from khataapp.models import Party
import portal.views as portal_views

User = get_user_model()
results = []

def record(name, passed, detail=""):
    results.append({"name": name, "passed": passed, "detail": detail})
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name} - {detail}")

print("=" * 60)
print("STARTING STEP 7: PORTAL CUSTOMER MANAGEMENT VERIFICATION")
print("=" * 60)

# 1. Setup isolated test fixtures
test_owner, _ = User.objects.get_or_create(
    username="Step7_Portal_Owner",
    defaults={"email": "step7_owner@test.local", "is_staff": False}
)
test_admin, _ = User.objects.get_or_create(
    username="Step7_Portal_Admin",
    defaults={"email": "step7_admin@test.local", "is_staff": True, "is_superuser": True}
)
other_tenant, _ = User.objects.get_or_create(
    username="Step7_Other_Tenant",
    defaults={"email": "step7_other@test.local", "is_staff": False}
)

# Test Party 1: With owner and email
p_with_user, _ = Party.objects.get_or_create(
    name="Step7 Customer With User",
    party_type="customer",
    defaults={"owner": test_owner, "email": "customer1@test.local", "mobile": "9999900001"}
)
# Test Party 2: With owner but NO email
p_no_email, _ = Party.objects.get_or_create(
    name="Step7 Customer No Email",
    party_type="customer",
    defaults={"owner": test_owner, "email": "", "mobile": "9999900002"}
)
# Test Party 3: With NO owner (owner=None)
p_no_owner, _ = Party.objects.get_or_create(
    name="Step7 Customer No Owner",
    party_type="customer",
    defaults={"owner": None, "email": "", "mobile": "9999900003"}
)
# Test Party 4: Owned by other tenant
p_other_tenant, _ = Party.objects.get_or_create(
    name="Step7 Customer Other Tenant",
    party_type="customer",
    defaults={"owner": other_tenant, "email": "other@test.local", "mobile": "9999900004"}
)

client = Client()

# TEST 1: System check
try:
    from django.core.management import call_command
    call_command("check")
    record("1. Django System Check", True, "0 issues identified")
except Exception as e:
    record("1. Django System Check", False, str(e))

# TEST 2: Admin GET /portal/manage/customers/ renders 200 OK
try:
    client.force_login(test_admin)
    resp = client.get("/portal/manage/customers/")
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    record("2. Admin Authorized GET Request", True, f"HTTP {resp.status_code} OK")
except Exception as e:
    record("2. Admin Authorized GET Request", False, str(e))

# TEST 3: Party with User renders safely
try:
    client.force_login(test_admin)
    resp = client.get(f"/portal/manage/customers/?q={p_with_user.name}")
    content = resp.content.decode("utf-8")
    assert resp.status_code == 200
    assert p_with_user.name in content
    assert test_owner.username in content
    record("3. Party With User & Email Renders Safely", True, "Name & Owner rendered cleanly")
except Exception as e:
    record("3. Party With User & Email Renders Safely", False, str(e))

# TEST 4: Party with Owner but empty email renders safely
try:
    client.force_login(test_admin)
    resp = client.get(f"/portal/manage/customers/?q={p_no_email.name}")
    content = resp.content.decode("utf-8")
    assert resp.status_code == 200
    assert p_no_email.name in content
    assert test_owner.username in content
    record("4. Party With Owner But Empty Email Renders Safely", True, "Rendered without error")
except Exception as e:
    record("4. Party With Owner But Empty Email Renders Safely", False, str(e))

# TEST 5: Party with owner=None renders safely (formerly crashed with 500)
try:
    client.force_login(test_admin)
    resp = client.get(f"/portal/manage/customers/?q={p_no_owner.name}")
    content = resp.content.decode("utf-8")
    assert resp.status_code == 200
    assert p_no_owner.name in content
    assert "Unassigned" in content
    record("5. Party With Owner=None Renders Safely", True, "Displays 'Unassigned', no 500 error")
except Exception as e:
    record("5. Party With Owner=None Renders Safely", False, str(e))

# TEST 6: Tenant Isolation Check
try:
    client.force_login(test_owner)
    resp = client.get("/portal/manage/customers/")
    content = resp.content.decode("utf-8")
    assert resp.status_code == 200
    # test_owner should see their own customers, but NOT other_tenant customers
    assert p_with_user.name in content
    assert p_other_tenant.name not in content
    record("6. Tenant Isolation Scoping", True, "Non-staff user only sees own tenant parties")
except Exception as e:
    record("6. Tenant Isolation Scoping", False, str(e))

# TEST 7: Clickable Customer Detail Links
try:
    client.force_login(test_admin)
    resp = client.get(f"/portal/manage/customers/?q={p_with_user.name}")
    content = resp.content.decode("utf-8")
    expected_link = f"/app/party/view/{p_with_user.id}/"
    assert expected_link in content
    record("7. Clickable Detail Navigation Link", True, f"Link verified: {expected_link}")
except Exception as e:
    record("7. Clickable Detail Navigation Link", False, str(e))

# TEST 8: Full unfiltered page load (includes existing DB records including id=2 Rahul Verma)
try:
    client.force_login(test_admin)
    resp = client.get("/portal/manage/customers/")
    assert resp.status_code == 200
    content = resp.content.decode("utf-8")
    assert "Rahul Verma" in content
    record("8. Full Customer List With Unassigned DB Records", True, "200 OK, full table rendered safely")
except Exception as e:
    record("8. Full Customer List With Unassigned DB Records", False, str(e))

# TEST 9: Supplier Portal parity (/portal/manage/suppliers/)
try:
    client.force_login(test_admin)
    resp = client.get("/portal/manage/suppliers/")
    assert resp.status_code == 200
    record("9. Supplier Portal Parity Check", True, "200 OK on /portal/manage/suppliers/")
except Exception as e:
    record("9. Supplier Portal Parity Check", False, str(e))

print("=" * 60)
passed_count = sum(1 for r in results if r["passed"])
total_count = len(results)
print(f"STEP 7 VERIFICATION COMPLETE: {passed_count}/{total_count} PASSED")
print("=" * 60)

if passed_count == total_count:
    sys.exit(0)
else:
    sys.exit(1)

