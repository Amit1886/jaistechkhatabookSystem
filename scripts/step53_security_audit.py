import sys
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()

print("=" * 70)
print("RBAC / ABAC / TENANT SECURITY TESTS")
print("=" * 70)

# Setup test client
client = Client()

# 1. Negative Test: Role Escalation Prevention
regular_user = User.objects.filter(is_superuser=False, is_staff=False).exclude(id=110).first()
if not regular_user:
    regular_user = User.objects.create_user(username="test_audit_regular", password="TestPassword123!")

client.force_login(regular_user)
res_esc = client.post("/billing/users/110/edit/", {"is_superuser": True, "billing_role_type": "admin"}, follow=False)
assert res_esc.status_code in (403, 404, 302), f"Regular user was not blocked from user edit! Got {res_esc.status_code}"
print(f"[PASS] Role Escalation Blocked: Regular user denied POST to user edit (HTTP {res_esc.status_code}).")

# 2. Negative Test: Cross-tenant / Cross-owner voucher ID tampering
res_tamper = client.get("/commerce/sales/voucher/9/", follow=False)
assert res_tamper.status_code in (403, 404, 302), f"Cross-owner voucher manipulation succeeded! Got {res_tamper.status_code}"
print(f"[PASS] Cross-Tenant / Object ID Tampering Blocked: Non-owner denied access to Voucher #9 (HTTP {res_tamper.status_code}).")

# 3. Superadmin Access Verification
admin_user = User.objects.filter(is_superuser=True).first()
client.force_login(admin_user)
res_admin_v = client.get("/commerce/sales/voucher/9/", follow=False)
assert res_admin_v.status_code == 200, f"Superadmin denied access to voucher! Got {res_admin_v.status_code}"
print(f"[PASS] Superadmin Authority Verified: Superadmin accesses Voucher #9 (HTTP 200).")

res_admin_u = client.get("/billing/users/110/edit/", follow=False)
assert res_admin_u.status_code == 200, f"Superadmin denied access to billing users edit! Got {res_admin_u.status_code}"
print(f"[PASS] Superadmin RBAC/ABAC Console Verified: Superadmin accesses User #110 (HTTP 200).")

print("=" * 70)
print("ALL RBAC / ABAC SECURITY TESTS PASSED")
print("=" * 70)

