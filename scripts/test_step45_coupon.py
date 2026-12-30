import os
import sys
import django

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse
from commerce.models import Coupon

def test_coupon_workflows():
    print("=== Testing Step 45 Coupon Workflows ===")
    User = get_user_model()
    
    # 1. Setup Admin user
    admin_user = User.objects.filter(is_superuser=True).first()
    if not admin_user:
        admin_user = User.objects.first()
    
    client = Client()
    
    # Check unauthenticated access
    get_anon = client.get(reverse("commerce:coupon_create"))
    print("Anon GET coupon_create:", get_anon.status_code, "->", get_anon.headers.get("Location"))
    assert get_anon.status_code == 302, "Unauthenticated user must be redirected to login"

    # Login as admin
    client.force_login(admin_user)
    
    # GET create form
    get_resp = client.get(reverse("commerce:coupon_create"))
    print("Admin GET coupon_create:", get_resp.status_code)
    assert get_resp.status_code == 200, f"Expected 200, got {get_resp.status_code}"
    html = get_resp.content.decode("utf-8", errors="ignore")
    assert "name=\"title\"" in html and "name=\"code\"" in html, "Form fields must be rendered in HTML"
    print("Form rendered successfully in HTML!")

    # POST create valid coupon
    code = f"TEST{os.urandom(3).hex().upper()}"
    post_data = {
        "title": "Test 10% Off",
        "code": code,
        "description": "Test coupon description",
        "coupon_type": "discount",
        "discount_type": "percentage",
        "discount_value": "10.00",
        "max_discount": "50.00",
        "usage_limit": "100",
        "per_user_limit": "1",
        "min_order_amount": "200.00",
        "valid_from": "2026-11-06T10:00",
        "is_active": "on",
        "win_probability": "0.10",
    }
    create_resp = client.post(reverse("commerce:coupon_create"), post_data)
    print("Admin POST coupon_create:", create_resp.status_code, "->", create_resp.headers.get("Location"))
    assert create_resp.status_code == 302, f"Expected 302 redirect on success, got {create_resp.status_code}"
    
    # Verify coupon exists in DB
    created_coupon = Coupon.objects.filter(code=code).first()
    assert created_coupon is not None, "Coupon was not saved to database!"
    print(f"Coupon {code} successfully created in DB! ID: {created_coupon.id}")

    # POST duplicate coupon code
    dup_resp = client.post(reverse("commerce:coupon_create"), post_data)
    print("Admin POST duplicate coupon code:", dup_resp.status_code)
    assert dup_resp.status_code == 200, "Duplicate code submission should re-render form with errors (200)"
    dup_html = dup_resp.content.decode("utf-8", errors="ignore")
    assert "already exists" in dup_html or "Coupon with this Code already exists" in dup_html or "text-danger" in dup_html, "Form errors should be displayed in HTML"
    print("Duplicate code correctly rejected with validation error in HTML!")

    # GET coupon list
    list_resp = client.get(reverse("commerce:coupon_list"))
    print("Admin GET coupon_list:", list_resp.status_code)
    assert list_resp.status_code == 200

    # GET coupon edit
    edit_get = client.get(reverse("commerce:coupon_edit", kwargs={"pk": created_coupon.pk}))
    print("Admin GET coupon_edit:", edit_get.status_code)
    assert edit_get.status_code == 200

    # POST coupon edit
    post_data["title"] = "Updated Test 15% Off"
    post_data["discount_value"] = "15.00"
    edit_post = client.post(reverse("commerce:coupon_edit", kwargs={"pk": created_coupon.pk}), post_data)
    print("Admin POST coupon_edit:", edit_post.status_code, "->", edit_post.headers.get("Location"))
    assert edit_post.status_code == 302
    created_coupon.refresh_from_db()
    assert created_coupon.title == "Updated Test 15% Off"
    print("Coupon edit successfully updated DB!")

    # Check RBAC: User with USER role cannot create coupon
    user_grp, _ = Group.objects.get_or_create(name="user")
    normal_user = User.objects.filter(is_superuser=False, is_staff=False).exclude(id=admin_user.id).first()
    if not normal_user:
        normal_user = User.objects.create_user(
            username=f"customer_{os.urandom(3).hex()}",
            email=f"customer_{os.urandom(3).hex()}@test.com",
            password="testpassword123",
            role="customer",
        )
    normal_user.groups.set([user_grp])
    
    user_client = Client()
    user_client.force_login(normal_user)
    user_get = user_client.get(reverse("commerce:coupon_create"))
    print("Normal user GET coupon_create:", user_get.status_code, "->", user_get.headers.get("Location"))
    assert user_get.status_code == 302, "Normal view-only user should be denied and redirected"

    # Clean up test coupon
    created_coupon.delete()
    print("Cleaned up test coupon.")

    print("\nALL COUPON WORKFLOW TESTS PASSED!")

if __name__ == "__main__":
    test_coupon_workflows()
