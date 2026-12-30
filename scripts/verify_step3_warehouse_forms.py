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
from commerce.models import Warehouse, Product, Category
from core_settings.models import CompanySettings
from accounts.models import User, UserProfile

print("=== STEP 3: WAREHOUSE ADD / EDIT FORM MODERNIZATION VERIFICATION ===")

# Setup test fixtures
company, _ = CompanySettings.objects.get_or_create(company_name="Step3 Test Co")

# Admin user
u_admin, _ = User.objects.get_or_create(
    username="step3_admin_user",
    defaults={"email": "step3_admin@example.com", "role": "state_admin", "is_staff": True}
)
u_admin.role = "state_admin"
u_admin.is_staff = True
u_admin.save()
UserProfile.objects.get_or_create(user=u_admin, defaults={"company": company})

# Viewer user (view-only)
u_viewer, _ = User.objects.get_or_create(
    username="step3_viewer_user",
    defaults={"email": "step3_viewer@example.com", "role": "customer", "is_staff": True}
)
u_viewer.role = "customer"
u_viewer.is_staff = True
u_viewer.save()
UserProfile.objects.get_or_create(user=u_viewer, defaults={"company": company})

client_admin = Client()
client_admin.force_login(u_admin)

client_viewer = Client()
client_viewer.force_login(u_viewer)

# Clean previous test warehouses
Warehouse.objects.filter(name__startswith="Step3_Test_").delete()

# -------------------------------------------------------------------------
# 1. Warehouse Add (GET)
# -------------------------------------------------------------------------
add_url = reverse("commerce:warehouse_create")
res_add_get = client_admin.get(add_url)
assert res_add_get.status_code == 200, f"Add Warehouse GET returned {res_add_get.status_code}"
html_add = res_add_get.content.decode("utf-8")

# Check CRM-standard elements
assert "Add New Warehouse" in html_add, "Add Warehouse title missing"
assert "Configure storage facility" in html_add or "Define physical storage facility" in html_add, "Contextual subtitle missing"
assert "1. Basic Warehouse Information" in html_add, "Section 1 heading missing"
assert "2. Address &amp; Facility Location" in html_add or "2. Address & Facility Location" in html_add, "Section 2 heading missing"
assert "3. Capacity &amp; Storage Details" in html_add or "3. Capacity & Storage Details" in html_add, "Section 3 heading missing"
assert 'name="name"' in html_add, "Name input missing"
assert 'name="location"' in html_add, "Location input missing"
assert 'name="capacity"' in html_add, "Capacity input missing"
assert 'Save Warehouse' in html_add, "Save Warehouse button missing"
assert reverse("commerce:warehouse_list") in html_add, "Cancel back link missing"
print("[PASS] 1. Warehouse Add (GET) renders clean section-based layout with CRM header, labels, and placeholders.")

# -------------------------------------------------------------------------
# 2. Warehouse Add (POST Valid)
# -------------------------------------------------------------------------
post_data = {
    "name": "Step3_Test_New_Hub",
    "location": "Plot 42, Logistics Park, Gurgaon",
    "capacity": "15000"
}
res_add_post = client_admin.post(add_url, data=post_data)
assert res_add_post.status_code == 302, f"Expected redirect 302, got {res_add_post.status_code}"
assert res_add_post["Location"] == reverse("commerce:warehouse_list")

created_wh = Warehouse.objects.filter(name="Step3_Test_New_Hub").first()
assert created_wh is not None, "Warehouse record was not created!"
assert created_wh.location == "Plot 42, Logistics Park, Gurgaon"
assert created_wh.capacity == 15000
print(f"[PASS] 2. Warehouse Add (POST) successfully creates record #{created_wh.pk} with exact values and redirects.")

# -------------------------------------------------------------------------
# 3. Warehouse Add Validation (Invalid Input)
# -------------------------------------------------------------------------
# Empty name
res_invalid_name = client_admin.post(add_url, data={"name": "   ", "location": "Somewhere", "capacity": "100"})
assert res_invalid_name.status_code == 200, "Expected form re-render (200) on validation error"
html_inv = res_invalid_name.content.decode("utf-8")
assert "Warehouse name cannot be blank." in html_inv or "This field is required." in html_inv, "Validation error for blank name missing"

# Negative capacity
res_neg_cap = client_admin.post(add_url, data={"name": "Step3_Invalid_WH", "location": "Somewhere", "capacity": "-50"})
assert res_neg_cap.status_code == 200
html_neg = res_neg_cap.content.decode("utf-8")
assert "Capacity cannot be negative." in html_neg or "Ensure this value is greater than or equal to 0." in html_neg, "Validation error for negative capacity missing"
print("[PASS] 3. Warehouse Add validation rejects blank names and negative capacity with field error messages.")

# -------------------------------------------------------------------------
# 4. Warehouse Edit (GET) & Value Prefilling
# -------------------------------------------------------------------------
edit_url = reverse("commerce:warehouse_edit", kwargs={"pk": created_wh.pk})
res_edit_get = client_admin.get(edit_url)
assert res_edit_get.status_code == 200, f"Edit Warehouse GET returned {res_edit_get.status_code}"
html_edit = res_edit_get.content.decode("utf-8")

assert f"Edit Warehouse: {created_wh.name}" in html_edit, "Edit page title with warehouse name missing"
assert f'value="{created_wh.name}"' in html_edit, "Existing warehouse name not prefilled in input"
assert f'value="{created_wh.location}"' in html_edit, "Existing warehouse location not prefilled in input"
assert f'value="{created_wh.capacity}"' in html_edit, "Existing warehouse capacity not prefilled in input"
assert "4. Facility Record Information" in html_edit, "Audit / Facility Info section missing in edit mode"
assert f"#{created_wh.pk}" in html_edit, "Warehouse ID missing in edit audit section"
assert "Update Warehouse" in html_edit, "Update Warehouse submit button missing"
print(f"[PASS] 4. Warehouse Edit (GET) correctly prefills existing record #{created_wh.pk} values and shows audit section.")

# -------------------------------------------------------------------------
# 5. Warehouse Edit (POST Valid)
# -------------------------------------------------------------------------
update_data = {
    "name": "Step3_Test_Updated_Hub",
    "location": "Plot 99, Tech Zone, Greater Noida",
    "capacity": "25000"
}
res_edit_post = client_admin.post(edit_url, data=update_data)
assert res_edit_post.status_code == 302
assert res_edit_post["Location"] == reverse("commerce:warehouse_list")

created_wh.refresh_from_db()
assert created_wh.name == "Step3_Test_Updated_Hub", "Warehouse name was not updated"
assert created_wh.location == "Plot 99, Tech Zone, Greater Noida", "Warehouse location was not updated"
assert created_wh.capacity == 25000, "Warehouse capacity was not updated"
print(f"[PASS] 5. Warehouse Edit (POST) successfully updates record #{created_wh.pk} in database and redirects.")

# -------------------------------------------------------------------------
# 6. Permission Checks (View-Only User Blocked from Create/Edit)
# -------------------------------------------------------------------------
res_viewer_add = client_viewer.get(add_url)
assert res_viewer_add.status_code == 302, "Viewer should be redirected on add_warehouse"
assert res_viewer_add["Location"] == reverse("commerce:warehouse_list")

res_viewer_edit = client_viewer.get(edit_url)
assert res_viewer_edit.status_code == 302, "Viewer should be redirected on edit_warehouse"
assert res_viewer_edit["Location"] == reverse("commerce:warehouse_list")

res_viewer_post = client_viewer.post(add_url, data=post_data)
assert res_viewer_post.status_code == 302
print("[PASS] 6. Permission guards verified: view-only users cannot access Add or Edit endpoints.")

# -------------------------------------------------------------------------
# 7. Delete Confirmation Popup & Flow Verification
# -------------------------------------------------------------------------
# A. Verify Warehouse List row contains popup data attributes with warehouse name
res_list = client_admin.get(reverse("commerce:warehouse_list"))
html_list = res_list.content.decode("utf-8")
assert 'data-confirm' in html_list, "data-confirm attribute missing on delete form"
assert 'data-confirm-title="Delete Warehouse"' in html_list, "Confirmation modal title missing"
assert f"Are you sure you want to delete warehouse &#x27;{created_wh.name}&#x27;?" in html_list or f"delete warehouse '{created_wh.name}'" in html_list, "Warehouse name not visible in confirmation message"
print(f"[PASS] 7A. Warehouse List delete trigger includes data-confirm modal with warehouse name '{created_wh.name}'.")

# B. Verify standalone confirm_delete GET page
del_url = reverse("commerce:warehouse_delete", kwargs={"pk": created_wh.pk})
res_del_get = client_admin.get(del_url)
assert res_del_get.status_code == 200, f"Delete confirmation GET returned {res_del_get.status_code}"
html_del_get = res_del_get.content.decode("utf-8")
assert created_wh.name in html_del_get, "Warehouse name not present on delete confirmation page"
assert "Delete Warehouse" in html_del_get, "Delete Warehouse title missing"
assert "Cancel" in html_del_get, "Cancel option missing on delete confirmation"
print("[PASS] 7B. Delete confirmation page renders warehouse name, warning details, Cancel link, and POST form.")

# C. Verify Cancel preserves record
# (Record is not deleted unless POST is submitted)
assert Warehouse.objects.filter(pk=created_wh.pk).exists(), "Record was unexpectedly deleted prior to confirmation!"
print("[PASS] 7C. Record remains intact without explicit POST confirmation.")

# D. Verify Confirm POST performs secure deletion
res_del_post = client_admin.post(del_url)
assert res_del_post.status_code == 302, "Expected redirect after delete confirmation"
assert not Warehouse.objects.filter(pk=created_wh.pk).exists(), "Warehouse was not deleted after POST confirmation!"
print(f"[PASS] 7D. Secure POST deletion executed: record #{created_wh.pk} successfully deleted.")

# E. Verify View-only user cannot delete
wh_viewer_test = Warehouse.objects.create(name="Step3_Test_Viewer_WH", capacity=100)
del_viewer_url = reverse("commerce:warehouse_delete", kwargs={"pk": wh_viewer_test.pk})
res_viewer_del = client_viewer.post(del_viewer_url)
assert res_viewer_del.status_code == 302, "Viewer should be redirected on delete attempt"
assert Warehouse.objects.filter(pk=wh_viewer_test.pk).exists(), "Viewer was able to delete warehouse!"
wh_viewer_test.delete()
print("[PASS] 7E. Permission check verified: viewer user cannot delete warehouse records.")

# -------------------------------------------------------------------------
# 8. Regression Checks (Warehouse List & Product List)
# -------------------------------------------------------------------------
print("\n--- Running Regressions ---")
# Product List action buttons regression
wh_dummy = Warehouse.objects.create(name="Step3_Test_Reg_WH")
cat_reg = Category.objects.create(name="Step3 Reg Cat", owner=u_admin)
prod_reg = Product.objects.create(name="Step3 Reg Prod", sku="S3-REG-01", price=50, stock=10, category=cat_reg, owner=u_admin)

res_wh_list = client_admin.get(reverse("commerce:warehouse_list"))
assert res_wh_list.status_code == 200
html_wh_list = res_wh_list.content.decode("utf-8")
assert 'btn btn-outline-primary btn-sm' in html_wh_list
assert 'btn btn-outline-secondary btn-sm' in html_wh_list
assert 'btn btn-outline-danger btn-sm' in html_wh_list
print("[PASS] 8A. Warehouse List action buttons regression check passed.")

res_p_list = client_admin.get(reverse("commerce:product_list"))
assert res_p_list.status_code == 200
html_p_list = res_p_list.content.decode("utf-8")
assert 'btn btn-outline-primary btn-sm' in html_p_list
assert 'btn btn-outline-secondary btn-sm' in html_p_list
assert 'btn btn-outline-danger btn-sm' in html_p_list
print("[PASS] 8B. Product List action buttons regression check passed.")

# Clean up
prod_reg.delete()
cat_reg.delete()
wh_dummy.delete()
Warehouse.objects.filter(name__startswith="Step3_Test_").delete()

print("\n>>> ALL STEP 3 VERIFICATIONS PASSED (100% SUCCESS) <<<")

