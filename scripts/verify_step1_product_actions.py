import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")

import django
django.setup()

from django.test.utils import setup_test_environment
setup_test_environment()

from django.test import Client
from django.urls import reverse
from commerce.models import Product, Category
from core_settings.models import CompanySettings
from accounts.models import User, UserProfile

print("=== STEP 1: PRODUCT LIST ACTION BUTTON STANDARDIZATION VERIFICATION ===")

# 1. URL Reversals
prod_id = 9999
view_url = reverse("commerce:product_detail", kwargs={"id": prod_id})
edit_url = reverse("commerce:product_edit", kwargs={"pk": prod_id})
del_url = reverse("commerce:product_delete", kwargs={"pk": prod_id})

assert view_url == f"/commerce/products/{prod_id}/", f"Unexpected view url: {view_url}"
assert edit_url == f"/commerce/products/{prod_id}/edit/", f"Unexpected edit url: {edit_url}"
assert del_url == f"/commerce/products/{prod_id}/delete/", f"Unexpected delete url: {del_url}"
print(f"[PASS] URLs reverse correctly:")
print(f"       View:   {view_url}")
print(f"       Edit:   {edit_url}")
print(f"       Delete: {del_url}")

# 2. Setup Test Fixtures
company1, _ = CompanySettings.objects.get_or_create(company_name="Step1 Test Co")

# Admin user (can edit and delete)
u_admin, _ = User.objects.get_or_create(
    username="step1_admin_user",
    defaults={"email": "step1_admin@example.com", "role": "state_admin", "is_staff": True}
)
u_admin.role = "state_admin"
u_admin.is_staff = True
u_admin.save()
p_admin, _ = UserProfile.objects.get_or_create(user=u_admin, defaults={"company": company1})

# Viewer user (view-only)
u_viewer, _ = User.objects.get_or_create(
    username="step1_viewer_user",
    defaults={"email": "step1_viewer@example.com", "role": "customer", "is_staff": True}
)
u_viewer.role = "customer"
u_viewer.is_staff = True
u_viewer.save()
p_viewer, _ = UserProfile.objects.get_or_create(user=u_viewer, defaults={"company": company1})

# Other company user (for tenant isolation)
company2, _ = CompanySettings.objects.get_or_create(company_name="Step1 Other Co")
u_other, _ = User.objects.get_or_create(
    username="step1_other_user",
    defaults={"email": "step1_other@example.com", "role": "state_admin", "is_staff": True}
)
u_other.is_staff = True
u_other.save()
p_other, _ = UserProfile.objects.get_or_create(user=u_other, defaults={"company": company2})

# Clean previous test products
Product.objects.filter(owner__in=[u_admin, u_viewer, u_other]).delete()

# Create test products
cat, _ = Category.objects.get_or_create(name="Standard Test Category", owner=u_admin)
prod_admin = Product.objects.create(
    name="Standardized Widget Alpha",
    sku="SWA-101",
    price=750.00,
    stock=25,
    category=cat,
    owner=u_admin
)

prod_viewer = Product.objects.create(
    name="Viewer Widget Beta",
    sku="VWB-202",
    price=120.00,
    stock=10,
    owner=u_viewer
)

prod_other = Product.objects.create(
    name="Other Co Secret Product",
    sku="OCP-999",
    price=9999.00,
    stock=5,
    owner=u_other
)

print("[PASS] Test fixtures created successfully.")

# 3. Verify Admin Product List Action Buttons Render
client_admin = Client()
client_admin.force_login(u_admin)

res_admin = client_admin.get(reverse("commerce:product_list"))
assert res_admin.status_code == 200, f"Expected 200, got {res_admin.status_code}"
html_admin = res_admin.content.decode("utf-8")

# Check that dropdown is completely removed
assert 'dropdown-toggle">Actions</button>' not in html_admin, "Dropdown Actions button still found!"
print("[PASS] Legacy 'Actions' dropdown successfully removed.")

# Check container
assert 'd-flex gap-1 justify-content-end align-items-center' in html_admin, "Flex action container missing!"
print("[PASS] CRM standard flex action container ('d-flex gap-1 justify-content-end align-items-center') present.")

# Check View button
p_view_url = reverse("commerce:product_detail", kwargs={"id": prod_admin.id})
assert p_view_url in html_admin, f"View URL {p_view_url} not in output"
assert 'btn btn-outline-primary btn-sm' in html_admin, "View button outline-primary missing"
assert 'bi bi-eye' in html_admin, "View button icon bi-eye missing"
assert 'title="View"' in html_admin, "View button title missing"
assert f'aria-label="View product {prod_admin.name}"' in html_admin, "Accessible aria-label missing on View"
print("[PASS] View button matches CRM Lead Operations standard (btn-outline-primary, bi-eye, title='View', aria-label).")

# Check Edit button
p_edit_url = reverse("commerce:product_edit", kwargs={"pk": prod_admin.id})
assert p_edit_url in html_admin, f"Edit URL {p_edit_url} not in output"
assert 'btn btn-outline-secondary btn-sm' in html_admin, "Edit button outline-secondary missing"
assert 'bi bi-pencil' in html_admin, "Edit button icon bi-pencil missing"
assert 'title="Edit"' in html_admin, "Edit button title missing"
assert f'aria-label="Edit product {prod_admin.name}"' in html_admin, "Accessible aria-label missing on Edit"
print("[PASS] Edit button matches CRM Lead Operations standard (btn-outline-secondary, bi-pencil, title='Edit', aria-label).")

# Check Delete button & form
p_del_url = reverse("commerce:product_delete", kwargs={"pk": prod_admin.id})
assert p_del_url in html_admin, f"Delete URL {p_del_url} not in output"
assert 'btn btn-outline-danger btn-sm' in html_admin, "Delete button outline-danger missing"
assert 'bi bi-trash' in html_admin, "Delete button icon bi-trash missing"
assert 'title="Delete"' in html_admin, "Delete button title missing"
assert 'data-confirm' in html_admin, "Delete confirmation data-confirm missing"
print("[PASS] Delete button matches CRM destructive standard (btn-outline-danger, bi-trash, data-confirm, title='Delete').")

# 4. Verify Viewer Permission-Guarded Rendering (No Edit/Delete)
client_viewer = Client()
client_viewer.force_login(u_viewer)

res_viewer = client_viewer.get(reverse("commerce:product_list"))
assert res_viewer.status_code == 200
html_viewer = res_viewer.content.decode("utf-8")

pv_view_url = reverse("commerce:product_detail", kwargs={"id": prod_viewer.id})
pv_edit_url = reverse("commerce:product_edit", kwargs={"pk": prod_viewer.id})
pv_del_url = reverse("commerce:product_delete", kwargs={"pk": prod_viewer.id})

assert pv_view_url in html_viewer, "Viewer should see View button"
assert pv_edit_url not in html_viewer, "Viewer should NOT see Edit button"
assert pv_del_url not in html_viewer, "Viewer should NOT see Delete button"
assert 'btn-outline-danger' not in html_viewer, "Viewer should NOT see danger delete button"
print("[PASS] Permission guard verified: viewer role only sees View button, no unauthorized Edit/Delete.")

# 5. Verify Tenant Isolation
assert "Standardized Widget Alpha" in html_admin
assert "Other Co Secret Product" not in html_admin, "Tenant leak detected: other company's product shown!"
print("[PASS] Tenant isolation verified: user only sees their own products.")

# 6. Verify Action Endpoints Functionality
res_view_page = client_admin.get(p_view_url)
assert res_view_page.status_code == 200, f"Product detail returned {res_view_page.status_code}"
assert "Standardized Widget Alpha" in res_view_page.content.decode("utf-8")
print(f"[PASS] Product detail endpoint ({p_view_url}) returns HTTP 200.")

res_edit_page = client_admin.get(p_edit_url)
assert res_edit_page.status_code == 200, f"Product edit returned {res_edit_page.status_code}"
assert "Standardized Widget Alpha" in res_edit_page.content.decode("utf-8")
print(f"[PASS] Product edit endpoint ({p_edit_url}) returns HTTP 200.")

# Test actual deletion via POST
del_target_id = prod_admin.id
res_del = client_admin.post(p_del_url)
assert res_del.status_code == 302, f"Expected redirect after delete, got {res_del.status_code}"
assert not Product.objects.filter(id=del_target_id).exists(), "Product was not deleted from database!"
print(f"[PASS] Product delete endpoint ({p_del_url}) successfully deleted record and redirected.")

# Clean up fixtures safely
Product.objects.filter(owner__in=[u_admin, u_viewer, u_other]).delete()
Category.objects.filter(owner__in=[u_admin, u_viewer, u_other]).delete()

print("\n>>> ALL VERIFICATION CHECKS PASSED (100% SUCCESS) <<<")
