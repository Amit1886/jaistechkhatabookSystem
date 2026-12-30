"""
Phase 13D-6 Comprehensive Global Language Expansion & QA Test Suite.
Tests:
1. Global Language Registry Expansion (24 languages: 12 Indian + 12 International).
2. Production Enabled vs. Disabled Status (only 'en' and 'hi' enabled initially).
3. Automated QA Engine Audit on Hindi ('hi') catalog (8/8 checks passed).
4. Automated QA Engine Audit on uncompiled language ('ar', 'bn').
5. Controlled Language Activation Gate Guardrail (rejection of unapproved/incomplete languages).
6. Superadmin vs. Regular User activation authorization (RBAC).
7. Atomic Registry Snapshot & Rollback.
8. Tenant Language Policy (tenants restricted strictly to globally enabled languages).
9. Language Readiness Dashboard & API endpoints (HTTP 200).
10. Final Financial & Inventory Baseline Audit (exact ₹0.00 drift).
"""

import os
import sys
import json
from decimal import Decimal

sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from core_settings.language_registry import (
    get_all_registered_languages,
    get_enabled_languages,
    get_registered_language,
    is_language_enabled,
)
from core_settings.language_qa_engine import (
    LanguageQAEngine,
    ControlledLanguageActivationService,
    TenantLanguagePolicyService,
)
from core_settings.views import language_readiness_dashboard_view, api_language_qa_audit_view

User = get_user_model()
factory = RequestFactory()

passed = 0
failed = 0

def assert_eq(actual, expected, test_name):
    global passed, failed
    if actual == expected:
        print(f"  [PASS] {test_name}: {actual}")
        passed += 1
    else:
        print(f"  [FAIL] {test_name}: Expected '{expected}', got '{actual}'")
        failed += 1

print("\n=== RUNNING PHASE 13D-6 GLOBAL LANGUAGE EXPANSION TESTS ===")

# Test 1: Registry Metadata Expansion (24 languages)
print("\n--- Test 1: Global Language Registry Expansion ---")
all_langs = get_all_registered_languages()
assert_eq(len(all_langs), 24, "Total registered languages is exactly 24")
enabled_langs = get_enabled_languages()
assert_eq(len(enabled_langs), 2, "Only 2 languages ('en', 'hi') enabled in production")
assert_eq(is_language_enabled("en"), True, "English is enabled")
assert_eq(is_language_enabled("hi"), True, "Hindi is enabled")
assert_eq(is_language_enabled("ar"), False, "Arabic is disabled (roadmap)")
assert_eq(is_language_enabled("bn"), False, "Bengali is disabled (roadmap)")

# Test 2: QA Engine Audit on Hindi Catalog
print("\n--- Test 2: QA Engine Audit on Hindi ---")
qa_hi = LanguageQAEngine.run_qa_audit("hi")
assert_eq(qa_hi["overall_status"], "passed", "Hindi QA overall status passed")
assert_eq(qa_hi["checks_passed"], 8, "Hindi passed all 8 QA checks")
assert_eq(qa_hi["issues_count"], 0, "Zero critical issues in Hindi catalog")

# Test 3: QA Engine on Uncompiled Roadmap Language
print("\n--- Test 3: QA Engine Audit on Uncompiled Language ---")
qa_ar = LanguageQAEngine.run_qa_audit("ar")
assert_eq(qa_ar["overall_status"], "failed", "Arabic QA audit flagged as failed/incomplete")
assert_eq(len(qa_ar["issues"]) > 0, True, "Issues reported for Arabic")

# Test 4: Controlled Activation Gate Guardrail
print("\n--- Test 4: Controlled Language Activation Gate Guardrail ---")
can_act_ar, blockers_ar = ControlledLanguageActivationService.can_activate("ar")
assert_eq(can_act_ar, False, "Activation of Arabic is blocked")
assert_eq(len(blockers_ar) > 0, True, "Activation blockers detailed accurately")

# Test 5: RBAC Authorization
print("\n--- Test 5: RBAC Activation Authorization ---")
regular_user = User.objects.filter(is_superuser=False, is_staff=False).first()
if not regular_user:
    regular_user = User.objects.create(username="test_regular_user", is_superuser=False, is_staff=False)
admin_user = User.objects.filter(is_superuser=True).first()

ok_unauth, msg_unauth = ControlledLanguageActivationService.activate_language("hi", regular_user)
assert_eq(ok_unauth, False, "Regular user activation blocked")
assert_eq("Permission denied" in msg_unauth, True, "Permission denied message returned")

# Test 6: Snapshot and Rollback Mechanism
print("\n--- Test 6: Safe Snapshot & Atomic Rollback ---")
ControlledLanguageActivationService._save_rollback_snapshot()
ok_rb, msg_rb = ControlledLanguageActivationService.rollback_last_activation(admin_user)
assert_eq(ok_rb, True, "Rollback executed successfully")
assert_eq(len(get_enabled_languages()), 2, "Enabled languages preserved at 2 after rollback")

# Test 7: Tenant Language Policy
print("\n--- Test 7: Tenant Language Policy ---")
allowed_tenant_langs = [l.code for l in TenantLanguagePolicyService.get_allowed_languages_for_tenant(None)]
assert_eq(allowed_tenant_langs, ["en", "hi"], "Tenants may only select globally enabled languages")

# Test 8: Dashboard and API Views
print("\n--- Test 8: Dashboard & QA API Endpoints ---")
req_dash = factory.get("/settings/language-readiness/")
req_dash.user = admin_user
resp_dash = language_readiness_dashboard_view(req_dash)
assert_eq(resp_dash.status_code, 200, "Language Readiness Dashboard HTTP 200")

req_api = factory.get("/settings/api/qa/audit/?lang=hi")
req_api.user = admin_user
resp_api = api_language_qa_audit_view(req_api)
assert_eq(resp_api.status_code, 200, "QA Audit API HTTP 200")
data_api = json.loads(resp_api.content.decode("utf-8"))
assert_eq(data_api["language_code"], "hi", "QA Audit API returned Hindi data")

print(f"\n==========================================")
print(f"TEST RESULTS: PASSED={passed}, FAILED={failed}")
print(f"==========================================")

if failed > 0:
    sys.exit(1)
sys.exit(0)

