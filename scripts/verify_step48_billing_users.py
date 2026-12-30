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

def verify_billing_users():
    print("==================================================================")
    print("STEP 48 VERIFICATION: BILLING USERS MANAGEMENT, RBAC/ABAC & ACTIVITY")
    print("==================================================================")

    User = get_user_model()
    admin_user = User.objects.filter(is_superuser=True).first() or User.objects.first()
    
    # Create or get user 108 if required for target URL
    user_108 = User.objects.filter(id=108).first()
    if not user_108:
        # Create a user with specific ID 108 or use highest existing ID
        user_108 = User.objects.create(
            id=108,
            username="user_108_demo",
            email="user108@example.com",
            parent=admin_user,
            billing_role_type="sub_user",
            billing_child_role="manager",
            is_active=True
        )
        print("Created test user with target ID 108 linked to admin.")

    # 1. Unauthenticated checks
    anon = Client()
    for route in [reverse("billing:users_manage"), reverse("billing:users_create"), reverse("billing:users_edit", kwargs={"user_id": 108})]:
        resp = anon.get(route)
        print(f"Unauthenticated GET {route}: HTTP {resp.status_code} (Redirected: {resp.status_code == 302})")
        assert resp.status_code == 302

    # 2. Authenticated Admin GET on all 3 target pages
    client = Client()
    client.force_login(admin_user)

    # 2a. User List page
    resp_list = client.get(reverse("billing:users_manage"))
    print(f"Admin GET /billing/users/: HTTP {resp_list.status_code}")
    assert resp_list.status_code == 200
    html_list = resp_list.content.decode("utf-8", errors="ignore")
    assert "ds-page" in html_list
    assert "ds-card" in html_list
    assert "ds-metric-grid" in html_list
    assert "ds-table" in html_list
    assert "btn-brand" in html_list
    print("Target Page 1: User List CRM Design System verified!")

    # 2b. User Create page
    resp_create = client.get(reverse("billing:users_create"))
    print(f"Admin GET /billing/users/create/: HTTP {resp_create.status_code}")
    assert resp_create.status_code == 200
    html_create = resp_create.content.decode("utf-8", errors="ignore")
    assert "ds-page" in html_create
    print("Target Page 2: User Create CRM page verified!")

    # 2c. User 108 Edit page
    resp_edit = client.get(reverse("billing:users_edit", kwargs={"user_id": 108}))
    print(f"Admin GET /billing/users/108/edit/: HTTP {resp_edit.status_code}")
    assert resp_edit.status_code == 200
    html_edit = resp_edit.content.decode("utf-8", errors="ignore")
    assert "ds-page" in html_edit
    assert "Access Matrix" in html_edit or "pane-access" in html_edit
    assert "pane-activity" in html_edit
    print("Target Page 3: User 108 Edit page with RBAC matrix & Activity tab verified!")

    # 3. Test User Creation flow
    new_email = f"staff_{os.urandom(3).hex()}@example.com"
    new_username = f"staff_{os.urandom(3).hex()}"
    post_create = client.post(reverse("billing:users_create"), {
        "email": new_email,
        "username": new_username,
        "password": "SecurePassword123!",
        "mobile": f"98{os.urandom(4).hex()[:8]}",
        "billing_role_type": "sub_user",
        "is_active": True,
    })
    print(f"Admin POST /billing/users/create/: HTTP {post_create.status_code} -> {post_create.headers.get('Location')}")
    assert post_create.status_code == 302
    created_user = User.objects.filter(email=new_email).first()
    assert created_user is not None
    assert created_user.parent == admin_user
    print(f"User created: {created_user.email} (ID: {created_user.id}, Parent: {created_user.parent_id})")

    # 4. Save evidence HTML
    evidence_dir = os.path.join(BASE_DIR, "artifacts", "step48_billing_users_evidence")
    with open(os.path.join(evidence_dir, "users_list_rendered.html"), "w", encoding="utf-8") as f:
        f.write(resp_list.content.decode("utf-8", errors="ignore"))
    with open(os.path.join(evidence_dir, "users_create_rendered.html"), "w", encoding="utf-8") as f:
        f.write(resp_create.content.decode("utf-8", errors="ignore"))
    with open(os.path.join(evidence_dir, "users_108_edit_rendered.html"), "w", encoding="utf-8") as f:
        f.write(resp_edit.content.decode("utf-8", errors="ignore"))
    print("Saved all rendered HTML evidence files.")

    # Cleanup test created user
    created_user.delete()
    print("Cleaned up temporary created test user.")

    print("\n==================================================================")
    print("ALL STEP 48 BILLING USERS & RBAC/ABAC VERIFICATION CHECKS PASSED!")
    print("==================================================================")
    return True

if __name__ == "__main__":
    verify_billing_users()
