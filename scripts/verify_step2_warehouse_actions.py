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
from commerce.models import Warehouse, Product, Category, Stock
from core_settings.models import CompanySettings
from accounts.models import User, UserProfile

print("=== STEP 2: WAREHOUSE LIST ACTION BUTTON STANDARDIZATION VERIFICATION ===")

# 1. URL Reversals
wh_id = 8888
view_url = reverse("commerce:warehouse_view", kwargs={"pk": wh_id})
edit_url = reverse("commerce:warehouse_edit", kwargs={"pk": wh_id})
del_url = reverse("commerce:warehouse_delete", kwargs={"pk": wh_id})
add_url = reverse("commerce:warehouse_create")

assert view_url == f"/commerce/warehouses/{wh_id}/", f"Unexpected view url: {view_url}"
assert edit_url == f"/commerce/warehouses/{wh_id}/edit/", f"Unexpected edit url: {edit_url}"
assert del_url == f"/commerce/warehouses/{wh_id}/delete/", f"Unexpected delete url: {del_url}"
assert add_url == "/commerce/warehouses/new/", f"Unexpected add url: {add_url}"
print(f"[PASS] Warehouse URLs reverse correctly:")
print(f"       View:   {view_url}")
print(f"       Edit:   {edit_url}")
print(f"       Delete: {del_url}")
print(f"       Add:    {add_url}")

# 2. Setup Isolated Test Fixtures
company1, _ = CompanySettings.objects.get_or_create(company_name="Step2 Test Co")

# Admin user (can edit and delete)
u_admin, _ = User.objects.get_or_create(
    username="step2_admin_user",
    defaults={"email": "step2_admin@example.com", "role": "state_admin", "is_staff": True}
)
u_admin.role = "state_admin"
u_admin.is_staff = True
u_admin.save()
p_admin, _ = UserProfile.objects.get_or_create(user=u_admin, defaults={"company": company1})

# Viewer user (view-only)
u_viewer, _ = User.objects.get_or_create(
    username="step2_viewer_user",
    defaults={"email": "step2_viewer@example.com", "role": "customer", "is_staff": True}
)
u_viewer.role = "customer"
u_viewer.is_staff = True
u_viewer.save()
p_viewer, _ = UserProfile.objects.get_or_create(user=u_viewer, defaults={"company": company1})

# Clean previous test warehouses
Warehouse.objects.filter(name__startswith="Step2_Test_WH_").delete()

wh_test = Warehouse.objects.create(
    name="Step2_Test_WH_Central_Hub",
    location="Sector 62, Noida",
    capacity=5000
)

wh_delete_target = Warehouse.objects.create(
    name="Step2_Test_WH_Delete_Me",
    location="Temporary Yard",
    capacity=100
)

print("[PASS] Isolated test fixtures prepared.")

# 3. Verify Admin Warehouse List Action Buttons Render
client_admin = Client()
client_admin.force_login(u_admin)

res_admin = client_admin.get(reverse("commerce:warehouse_list"))
assert res_admin.status_code == 200, f"Expected 200, got {res_admin.status_code}"
html_admin = res_admin.content.decode("utf-8")

# Check that dropdown is completely removed
assert 'dropdown-toggle">Actions</button>' not in html_admin, "Dropdown Actions button still found in warehouse list!"
print("[PASS] Legacy 'Actions' dropdown successfully removed from Warehouse List.")

# Check container
assert 'd-flex gap-1 justify-content-end align-items-center' in html_admin, "Flex action container missing!"
print("[PASS] CRM standard flex action container ('d-flex gap-1 justify-content-end align-items-center') present.")

# Check Clickable record link on Name
wh_view_url = reverse("commerce:warehouse_view", kwargs={"pk": wh_test.id})
assert wh_view_url in html_admin, f"Warehouse View URL {wh_view_url} not in output"
assert f'>{wh_test.name}</a>' in html_admin, "Warehouse name link missing"
print("[PASS] Warehouse record name is a clickable link to warehouse view.")

# Check View button
assert 'btn btn-outline-primary btn-sm' in html_admin, "View button outline-primary missing"
assert 'bi bi-eye' in html_admin, "View button icon bi-eye missing"
assert 'title="View"' in html_admin, "View button title missing"
assert f'aria-label="View warehouse {wh_test.name}"' in html_admin, "Accessible aria-label missing on View"
print("[PASS] View button matches CRM Lead Operations / Product standard (btn-outline-primary, bi-eye, title='View', aria-label).")

# Check Edit button
wh_edit_url = reverse("commerce:warehouse_edit", kwargs={"pk": wh_test.id})
assert wh_edit_url in html_admin, f"Warehouse Edit URL {wh_edit_url} not in output"
assert 'btn btn-outline-secondary btn-sm' in html_admin, "Edit button outline-secondary missing"
assert 'bi bi-pencil' in html_admin, "Edit button icon bi-pencil missing"
assert 'title="Edit"' in html_admin, "Edit button title missing"
assert f'aria-label="Edit warehouse {wh_test.name}"' in html_admin, "Accessible aria-label missing on Edit"
print("[PASS] Edit button matches CRM Lead Operations / Product standard (btn-outline-secondary, bi-pencil, title='Edit', aria-label).")

# Check Delete button & form
wh_del_url = reverse("commerce:warehouse_delete", kwargs={"pk": wh_test.id})
assert wh_del_url in html_admin, f"Warehouse Delete URL {wh_del_url} not in output"
assert 'btn btn-outline-danger btn-sm' in html_admin, "Delete button outline-danger missing"
assert 'bi bi-trash' in html_admin, "Delete button icon bi-trash missing"
assert 'title="Delete"' in html_admin, "Delete button title missing"
assert 'data-confirm' in html_admin, "Delete confirmation data-confirm missing"
print("[PASS] Delete button matches CRM destructive standard (btn-outline-danger, bi-trash, data-confirm, title='Delete').")

# Check Top Toolbar Add Warehouse button for Admin
assert add_url in html_admin, "Add Warehouse button missing for admin"
print("[PASS] Add Warehouse button visible to authorized admin user.")

# 4. Verify Viewer Permission-Guarded Rendering (No Add/Edit/Delete)
client_viewer = Client()
client_viewer.force_login(u_viewer)

res_viewer = client_viewer.get(reverse("commerce:warehouse_list"))
assert res_viewer.status_code == 200
html_viewer = res_viewer.content.decode("utf-8")

assert wh_view_url in html_viewer, "Viewer should see View button"
assert wh_edit_url not in html_viewer, "Viewer should NOT see Edit button"
assert wh_del_url not in html_viewer, "Viewer should NOT see Delete button"
assert 'btn-outline-danger' not in html_viewer, "Viewer should NOT see danger delete button"
assert add_url not in html_viewer, "Viewer should NOT see Add Warehouse button"
print("[PASS] Permission guard verified: viewer role only sees View button, no unauthorized Add/Edit/Delete.")

# 5. Verify Action Endpoints Functionality
res_view_page = client_admin.get(wh_view_url)
assert res_view_page.status_code == 200, f"Warehouse view returned {res_view_page.status_code}"
assert wh_test.name in res_view_page.content.decode("utf-8")
print(f"[PASS] Warehouse view endpoint ({wh_view_url}) returns HTTP 200.")

res_edit_page = client_admin.get(wh_edit_url)
assert res_edit_page.status_code == 200, f"Warehouse edit returned {res_edit_page.status_code}"
assert wh_test.name in res_edit_page.content.decode("utf-8")
print(f"[PASS] Warehouse edit endpoint ({wh_edit_url}) returns HTTP 200.")

# Test actual deletion via POST on isolated test fixture
del_target_id = wh_delete_target.id
del_target_url = reverse("commerce:warehouse_delete", kwargs={"pk": del_target_id})
res_del = client_admin.post(del_target_url)
assert res_del.status_code == 302, f"Expected redirect after delete, got {res_del.status_code}"
assert not Warehouse.objects.filter(id=del_target_id).exists(), "Warehouse was not deleted from database!"
print(f"[PASS] Warehouse delete endpoint ({del_target_url}) successfully deleted isolated test record.")

# 6. Clean up test fixtures safely
Warehouse.objects.filter(name__startswith="Step2_Test_WH_").delete()
print("[PASS] Isolated test fixtures cleaned up safely.")

# 7. Regression check: Product Action Buttons
print("\n--- Running Product Actions Regression Check ---")
prod_reg = Product.objects.create(name="Regression Test Product", sku="REG-01", price=100, stock=5, owner=u_admin)
res_prod = client_admin.get(reverse("commerce:product_list"))
assert res_prod.status_code == 200
html_prod = res_prod.content.decode("utf-8")
assert 'btn btn-outline-primary btn-sm' in html_prod, "Product action button regression: outline-primary missing"
assert 'dropdown-toggle">Actions</button>' not in html_prod, "Product dropdown Actions returned!"
prod_reg.delete()
print("[PASS] Product actions regression check passed: Product List remains standardized.")

print("\n>>> ALL STEP 2 WAREHOUSE VERIFICATIONS PASSED (100% SUCCESS) <<<")
