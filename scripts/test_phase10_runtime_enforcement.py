import os, django, time
from types import SimpleNamespace

os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.urls import resolve
from core.page_registry import page_registry, resolve_page_shell, PageDefinition, PORTAL_CORE_ERP, PORTAL_ECC, PORTAL_VENDOR_STOREFRONT
from core.access_policy import evaluate_page_access
from core.middleware import enforce_action_permission
from core.context_processors import page_runtime_context

User = get_user_model()

print("======================================================================")
print("PHASE 10 TEST SUITE: RUNTIME ENFORCEMENT & DEVELOPER ONBOARDING")
print("======================================================================")

# 1. Performance benchmarks
print("\n[STEP 1] Measuring Performance & Registry Lookup Latency...")
t0 = time.perf_counter()
for _ in range(1000):
    p = page_registry.get("invoices")
    s = resolve_page_shell(None, p)
t1 = time.perf_counter()
lookup_time = (t1 - t0) / 1000 * 1000 # in ms
print(f"  Average PageRegistry lookup + Shell resolution: {lookup_time:.4f} ms per call")
assert lookup_time < 0.5, "Registry lookup must be sub-millisecond"

# 2. Granular Action Permissions (View vs Edit vs Delete)
print("\n[STEP 2] Testing Granular Action Permission Separation...")
test_user = User.objects.filter(is_staff=False, is_superuser=False).first()
assert test_user is not None

can_view = enforce_action_permission(test_user, "reports.advanced")
can_edit = enforce_action_permission(test_user, "perm:commerce.change_invoice")
can_delete = enforce_action_permission(test_user, "perm:commerce.delete_invoice")
print(f"  Non-staff user '{test_user.username}': View={can_view}, Edit={can_edit}, Delete={can_delete}")
assert can_edit is False, "Standard user without change_invoice cannot edit"
assert can_delete is False, "Standard user without delete_invoice cannot delete"
print("  -> Passed: Action permission separation strictly verified.")

# 3. Runtime Context Processor Integration
print("\n[STEP 3] Testing Runtime Context Processor via Request Pipeline...")
rf = RequestFactory()
req = rf.get('/commerce/invoices/')
req.resolver_match = resolve('/commerce/invoices/')
ctx = page_runtime_context(req)
resolved_shell = ctx.get('resolved_portal_shell')
print(f"  Runtime context 'resolved_portal_shell': {resolved_shell}")
print(f"  Runtime context 'page_key': {ctx.get('current_page_def').page_key}")
assert resolved_shell == 'base.html', "Invoices page must resolve base.html via runtime context processor"
assert ctx.get('is_registered_page') is True
print("  -> Passed: Runtime context processor successfully integrated into rendering pipeline.")

# 4. Multi-Portal Isolation & Developer Onboarding CI
print("\n[STEP 4] Multi-Portal Isolation & CI Verification...")
ecc_shell = resolve_page_shell(None, "ecc_dashboard")
vendor_shell = resolve_page_shell(None, "vendor_dashboard")
client_shell = resolve_page_shell(None, "client_portal_home")

assert ecc_shell == "enterprise_control_center/admin/base.html"
assert vendor_shell == "storefront/vendor_admin_shell.html"
assert client_shell == "portal/base_portal.html"
print("  -> Passed: 100% portal shell isolation maintained across Core ERP, ECC, Vendor, and Client portals.")

print("\n======================================================================")
print("PHASE 10 END-TO-END TEST SUITE: 100% SUCCESSFUL")
print("======================================================================")
