import os
import sys
import django

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from django.test.utils import setup_test_environment
setup_test_environment()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from khataapp.models import UserProfile

def verify_profile_management():
    print("==================================================================")
    print("STEP 47 VERIFICATION: GLOBAL PROFILE MANAGEMENT & SMART PROFILE UI")
    print("==================================================================")
    
    User = get_user_model()
    admin_user = User.objects.filter(is_superuser=True).first() or User.objects.first()
    other_user = User.objects.filter(is_superuser=False, is_staff=False).first()
    if not other_user:
        other_user = User.objects.create_user(username=f"profile_test_{os.urandom(3).hex()}", email=f"b_{os.urandom(3).hex()}@test.com", password="pass")

    # 1. Unauthenticated check
    anon = Client()
    resp_anon = anon.get(reverse("accounts:edit_profile"))
    print(f"Unauthenticated GET /accounts/dashboard/edit/: HTTP {resp_anon.status_code} (Redirected: {resp_anon.status_code == 302})")
    assert resp_anon.status_code == 302, "Unauthenticated user must be redirected to login"

    # 2. Authenticated GET Profile
    client = Client()
    client.force_login(admin_user)
    resp_get = client.get(reverse("accounts:edit_profile"))
    print(f"Authenticated GET /accounts/dashboard/edit/: HTTP {resp_get.status_code}")
    assert resp_get.status_code == 200, "Authenticated user must get HTTP 200"

    html = resp_get.content.decode("utf-8", errors="ignore")
    # Verify CRM design tokens
    assert "ds-page" in html, "Must contain .ds-page"
    assert "ds-card" in html, "Must contain .ds-card"
    assert "ds-toolbar" in html, "Must contain .ds-toolbar"
    assert "ds-metric-grid" in html, "Must contain .ds-metric-grid"
    assert "btn-brand" in html, "Must contain btn-brand"
    assert "nav-tabs" in html, "Must contain nav-tabs"
    print("CRM Design Tokens & Navigation Tabs verified in HTML!")

    # Verify tab sections exist
    assert "Personal & Contact" in html
    assert "Business & Company" in html
    assert "Banking & UPI" in html
    assert "Security & Permissions" in html
    assert "Preferences" in html
    print("All 5 Profile Management Sections present!")

    # 3. Test Profile Update via POST
    orig_name = admin_user.first_name
    orig_email = admin_user.email
    new_test_name = "Admin Master Profile"
    
    post_data = {
        "full_name": new_test_name,
        "email": admin_user.email,
        "mobile": "9876543210",
        "business_name": "Billentra Technologies Pvt Ltd",
        "business_type": "Retail & Wholesale",
        "gst_number": "07AAAAA0000A1Z5",
        "address": "123 Commercial Plaza, Connaught Place, New Delhi",
        "upi_id": "billentra@upi",
        "bank_name": "HDFC Bank",
        "account_number": "50100012345678",
        "ifsc_code": "HDFC0001234",
    }
    resp_post = client.post(reverse("accounts:edit_profile"), post_data)
    print(f"Profile Update POST: HTTP {resp_post.status_code} -> {resp_post.headers.get('Location')}")
    assert resp_post.status_code == 302, "Valid update should redirect with 302"

    # Verify changes persisted
    profile = UserProfile.objects.get(user=admin_user)
    assert profile.full_name == new_test_name
    assert profile.business_name == "Billentra Technologies Pvt Ltd"
    assert profile.mobile == "9876543210"
    print("Profile updates persisted successfully to Database!")

    # 4. Privilege Escalation Prevention Check
    # Verify that standard user cannot change role/superuser status via crafted POST
    client_b = Client()
    client_b.force_login(other_user)
    post_hack = {
        "full_name": "Tenant B Hacker",
        "email": other_user.email,
        "is_superuser": "True",
        "is_staff": "True",
        "role": "super_admin",
        "billing_access_level": "super_admin",
    }
    client_b.post(reverse("accounts:edit_profile"), post_hack)
    other_user.refresh_from_db()
    assert not other_user.is_superuser, "Standard user must NOT be able to escalate to superuser"
    assert not other_user.is_staff, "Standard user must NOT be able to escalate to staff"
    print("Privilege Escalation Protection: PASS (Privileged fields securely ignored)")

    # 5. User Isolation Check
    # User B cannot modify User A's profile
    prof_a_before = UserProfile.objects.get(user=admin_user).full_name
    client_b.post(reverse("accounts:edit_profile"), {"full_name": "Overwritten by B"})
    prof_a_after = UserProfile.objects.get(user=admin_user).full_name
    assert prof_a_before == prof_a_after, "User B must NOT alter User A's profile"
    print("Profile Isolation: PASS (User B can only modify own profile)")

    # 6. Save Evidence HTML
    evidence_path = os.path.join(BASE_DIR, "artifacts", "step47_global_profile_evidence", "profile_management_rendered.html")
    resp_final = client.get(reverse("accounts:edit_profile"))
    with open(evidence_path, "w", encoding="utf-8") as f:
        f.write(resp_final.content.decode("utf-8", errors="ignore"))
    print(f"Rendered evidence saved to: {evidence_path}")

    print("\n==================================================================")
    print("ALL STEP 47 PROFILE MANAGEMENT VERIFICATION CHECKS PASSED!")
    print("==================================================================")
    return True

if __name__ == "__main__":
    verify_profile_management()
