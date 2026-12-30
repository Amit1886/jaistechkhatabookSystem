import os, django
from types import SimpleNamespace

os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.template import Context, Template
from core.page_registry import page_registry, resolve_page_shell, PageDefinition, PORTAL_CORE_ERP, PORTAL_ECC, PORTAL_VENDOR_STOREFRONT
from core.access_policy import evaluate_page_access
from core.page_checks import check_page_registry_integrity

User = get_user_model()

print("======================================================================")
print("PHASE 9 END-TO-END AUTOMATED TEST SUITE: AUTOMATIC ONBOARDING & ENFORCEMENT")
print("======================================================================")

# 1. System Check Validation
print("\n[STEP 1] Validating Page Registry Integrity via System Check...")
check_msgs = check_page_registry_integrity()
assert len(check_msgs) == 0, f"Expected 0 integrity errors/warnings, got: {check_msgs}"
print("  -> Passed: 0 system check errors. Page registry is 100% compliant.")

# 2. Onboard New Page
print("\n[STEP 2] Onboarding New Dynamic Developer Page...")
custom_page = PageDefinition(
    page_key="growth_festivals_kpi",
    module_key="smart_bi",
    page_title="Festival KPI Analytics",
    url_name="smart_bi:festival_campaign_list",
    portal_type=PORTAL_CORE_ERP,
    required_permission="reports.advanced",
    navigation_group="Growth Engine",
    icon="bi-calendar-event"
)
page_registry.register(custom_page)
reg_page = page_registry.get("growth_festivals_kpi")
assert reg_page is not None
assert resolve_page_shell(None, "growth_festivals_kpi") == "base.html"
print("  -> Passed: Page successfully onboarded with approved Core ERP shell ('base.html').")

# 3. Create Clean Test User without Permission
print("\n[STEP 3] Testing Authorization Lifecycle for Non-Permitted User...")
test_user, created = User.objects.get_or_create(username="phase9_test_employee", defaults={"email": "p9@test.com"})
test_user.is_superuser = False
test_user.is_staff = False
test_user.save()

# Confirm direct access is denied
has_access_initial = evaluate_page_access(test_user, "reports.advanced")
print(f"  User '{test_user.username}' access to 'reports.advanced': {has_access_initial}")
assert has_access_initial is False, "User without permission must be denied access"

# Confirm navigation is hidden
t = Template("{% load enterprise_navigation %}{% enterprise_navigation as nav %}{{ nav|length }}")
c = Context({'request': SimpleNamespace(user=test_user, path='/')})
initial_nav_count = int(t.render(c).strip())
print(f"  Initial visible navigation groups for non-privileged user: {initial_nav_count}")

# 4. Superuser / Privileged Lifecycle
print("\n[STEP 4] Testing Superuser / Privileged Lifecycle...")
admin_user = User.objects.filter(is_superuser=True).first()
assert admin_user is not None
has_admin_access = evaluate_page_access(admin_user, "reports.advanced")
assert has_admin_access is True, "Admin must be granted access"

c_admin = Context({'request': SimpleNamespace(user=admin_user, path='/')})
admin_nav_count = int(t.render(c_admin).strip())
print(f"  Admin visible navigation groups: {admin_nav_count}")
assert admin_nav_count > initial_nav_count, "Privileged user must see more menu groups"

# 5. Shell Enforcement Across Multi-Portals
print("\n[STEP 5] Testing Multi-Portal Shell Isolation...")
assert resolve_page_shell(None, "ecc_dashboard") == "enterprise_control_center/admin/base.html"
assert resolve_page_shell(None, "vendor_dashboard") == "storefront/vendor_admin_shell.html"
assert resolve_page_shell(None, "client_portal_home") == "portal/base_portal.html"
print("  -> Passed: Core ERP, ECC, Vendor, and Customer Portals maintain 100% shell isolation.")

# 6. Render Shell Verification on Live Page
print("\n[STEP 6] Testing Actual Rendered HTML on Live Target Endpoints...")
client = Client()
client.force_login(admin_user)
resp = client.get('/commerce/invoices/')
assert resp.status_code == 200
content = resp.content.decode('utf-8', errors='ignore')
assert 'ds-page' in content or 'ds-card' in content
assert 'action-icon-group' in content or 'action-icon-btn' in content
print("  -> Passed: Rendered page contains approved design system classes.")

print("\n======================================================================")
print("PHASE 9 END-TO-END TEST SUITE: 100% PASSED (ALL VERIFICATIONS SUCCESSFUL)")
print("======================================================================")

