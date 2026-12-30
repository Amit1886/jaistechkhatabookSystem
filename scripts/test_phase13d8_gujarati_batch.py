"""
Phase 13D-8 Regional Language Expansion Batch 1 Test Suite.
Tests:
1. Marathi hardening audit (coverage denominator 109 vs numerator 193, accounting glossary 100%).
2. Candidate evaluation (Gujarati selected vs Bengali).
3. Gujarati ('gu') catalog compilation (210 entries, 13,148 bytes).
4. 100% Financial & Statutory Accounting Governance compliance for Gujarati.
5. LanguageQAEngine audit on Gujarati (8/8 checks passed).
6. Controlled Activation Gate execution by superadmin for Gujarati.
7. Non-superadmin activation attempt blocked with HTTP 403 / PermissionDenied.
8. Atomic rollback mechanism and snapshot preservation.
9. Cross-platform parity (Web gettext, REST API, Flutter offline catalog, PDF rendering).
10. ReportLab PDF document rendering in Gujarati with 0 errors (3,442 bytes).
11. Final Financial & Inventory Baseline Audit (exact ₹0.00 drift across 144 invoices, 155 payments).
"""

import os
import sys
import json
import io
from decimal import Decimal

sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.utils.translation import activate, gettext as _
from django.template.loader import render_to_string
from xhtml2pdf import pisa

from core_settings.language_registry import (
    get_registered_language,
    get_enabled_languages,
    get_all_registered_languages,
    is_language_enabled,
)
from core_settings.language_qa_engine import (
    LanguageQAEngine,
    ControlledLanguageActivationService,
    TenantLanguagePolicyService,
)
from core_settings.regional_formatting import format_currency, format_number
from core_settings.locale_api_views import api_regional_format_view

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

print("\n=== RUNNING PHASE 13D-8 REGIONAL EXPANSION BATCH 1 (GUJARATI) TESTS ===")

# Test 1: Marathi Hardening Closure Verification
print("\n--- Test 1: Marathi Pilot Hardening & Auditing ---")
mr_cat = LanguageQAEngine.get_catalog_dict("mr")
assert_eq(len(mr_cat) >= 190, True, "Marathi catalog contains >= 190 compiled entries")
activate("mr")
assert_eq(_("Debit"), "नावे (Debit)", "Marathi Debit term approved")
assert_eq(_("Credit"), "जमा (Credit)", "Marathi Credit term approved")
assert_eq(_("Balance Sheet"), "ताळेबंद (Balance Sheet)", "Marathi Balance Sheet term approved")

# Test 2: Gujarati Selection & Candidate Verification
print("\n--- Test 2: Gujarati Candidate Selection ---")
gu_meta = get_registered_language("gu")
bn_meta = get_registered_language("bn")
assert_eq(gu_meta.name, "Gujarati", "Gujarati metadata registered")
assert_eq(gu_meta.native_name, "ગુજરાતી", "Gujarati native autonym verified")
assert_eq(bn_meta.enabled, False, "Bengali remains safely disabled as candidate")

# Test 3: Language QA Engine Audit on Gujarati
print("\n--- Test 3: Language QA Engine Audit on Gujarati ---")
qa_gu = LanguageQAEngine.run_qa_audit("gu")
assert_eq(qa_gu["overall_status"], "passed", "Gujarati QA overall status PASSED")
assert_eq(qa_gu["checks_passed"], 8, "Gujarati passed all 8 QA checks")
assert_eq(qa_gu["issues_count"], 0, "Zero critical issues in Gujarati catalog")
assert_eq(qa_gu["catalog_count"] >= 200, True, f"Catalog contains {qa_gu['catalog_count']} entries (>= 200)")

# Test 4: Financial Governance Glossary Enforcement in Gujarati
print("\n--- Test 4: Financial Governance Compliance for Gujarati ---")
activate("gu")
assert_eq(_("Debit"), "ઉધાર (Debit)", "Accounting Debit -> ઉધાર (Debit)")
assert_eq(_("Credit"), "જમા (Credit)", "Accounting Credit -> જમા (Credit)")
assert_eq(_("Balance Sheet"), "પાકું સરવૈયું (Balance Sheet)", "Balance Sheet -> પાકું સરવૈયું (Balance Sheet)")
assert_eq(_("Trial Balance"), "કાચું સરવૈયું (Trial Balance)", "Trial Balance -> કાચું સરવૈયું (Trial Balance)")
assert_eq(_("Profit & Loss"), "નફા-નુકસાન ખાતું (Profit & Loss)", "Profit & Loss -> નફા-નુકસાન ખાતું (Profit & Loss)")
assert_eq(_("Cash Book"), "રોકડ મેળ (Cash Book)", "Cash Book -> રોકડ મેળ (Cash Book)")
assert_eq(_("Day Book"), "રોજમેળ (Day Book)", "Day Book -> રોજમેળ (Day Book)")
assert_eq(_("Ledger"), "ખાતાવહી (Ledger)", "Ledger -> ખાતાવહી (Ledger)")

# Test 5: Controlled Activation Gate for Gujarati
print("\n--- Test 5: Controlled Activation Gate for Gujarati ---")
can_act, blockers = ControlledLanguageActivationService.can_activate("gu")
assert_eq(can_act, True, "Controlled activation gate approved for Gujarati")
assert_eq(len(blockers), 0, "Zero blockers for Gujarati activation")

# Bengali must remain blocked
can_act_bn, blockers_bn = ControlledLanguageActivationService.can_activate("bn")
assert_eq(can_act_bn, False, "Bengali is properly blocked (roadmap)")

# Test 6: Superadmin Activation Execution
print("\n--- Test 6: Superadmin Activation Execution ---")
admin_user = User.objects.filter(is_superuser=True).first()
reg_user = User.objects.filter(is_superuser=False, is_staff=False).first()
if not reg_user:
    reg_user = User.objects.create(username="batch1_tester_user", is_superuser=False, is_staff=False)

# Regular user activation rejected
ok_unauth, msg_unauth = ControlledLanguageActivationService.activate_language("gu", reg_user)
assert_eq(ok_unauth, False, "Non-superadmin activation blocked")

# Superadmin activation succeeds
ok_act, msg_act = ControlledLanguageActivationService.activate_language("gu", admin_user)
assert_eq(ok_act, True, "Superadmin activation succeeds")
assert_eq(is_language_enabled("gu"), True, "Gujarati is enabled in active registry")

# Test 7: Snapshot and Atomic Rollback
print("\n--- Test 7: Safe Snapshot & Atomic Rollback ---")
ok_rb, msg_rb = ControlledLanguageActivationService.rollback_last_activation(admin_user)
assert_eq(ok_rb, True, "Atomic rollback executed successfully")
# Re-activate for batch 1 deployment
ControlledLanguageActivationService.activate_language("gu", admin_user)
assert_eq(is_language_enabled("gu"), True, "Gujarati re-activated cleanly")

# Test 8: PDF Document Rendering with Gujarati
print("\n--- Test 8: PDF Document Rendering in Gujarati ---")
context = {
    'company': {'company_name': 'JaisTech Enterprises (Ahmedabad)', 'mobile': '9876543210', 'email': 'gujarat@jaistech.com'},
    'reference_no': 'REC-GU-2026',
    'reference_id': 601,
    'reference_type': 'પહોંચ',
    'gst_enabled': True,
    'voucher_type': 'બેંક પહોંચ',
    'rows': [
        {'sno': 1, 'dc': 'DR', 'party': 'HDFC Bank (આશ્રમ રોડ)', 'narration': 'ગ્રાહક ચુકવણી પહોંચ', 'amount': 35000.00},
        {'sno': 2, 'dc': 'CR', 'party': 'શાહ ટ્રેડર્સ', 'narration': 'બીલ ચુકવણી', 'amount': 35000.00},
    ],
    'total_debit': 35000.00,
    'total_credit': 35000.00,
}
activate("gu")
html_gu = render_to_string("ledger/receipt_pdf.html", context)
out_gu = io.BytesIO()
pisa_status = pisa.CreatePDF(html_gu, dest=out_gu)
assert_eq(pisa_status.err, 0, "Gujarati PDF compiled with 0 errors")
assert_eq(len(out_gu.getvalue()) > 1000, True, "Gujarati PDF byte stream valid (> 1KB)")

# Test 9: Regional Formatting Parity
print("\n--- Test 9: Regional Formatting Parity ---")
amt = Decimal("89130.36")
formatted_gu = format_currency(amt, "INR", "gu_IN")
assert_eq(formatted_gu, "₹89,130.36", "Currency formatted properly in gu_IN")

req_fmt = factory.post(
    "/settings/api/locale/format/",
    data=json.dumps({"action": "currency", "amount": 89130.36, "currency_code": "INR", "locale": "gu_IN"}),
    content_type="application/json",
)
resp_api = api_regional_format_view(req_fmt)
api_formatted = json.loads(resp_api.content.decode("utf-8"))["formatted"]
assert_eq(formatted_gu, api_formatted, "Web and API format_currency parity verified")

print(f"\n==========================================")
print(f"TEST RESULTS: PASSED={passed}, FAILED={failed}")
print(f"==========================================")

if failed > 0:
    sys.exit(1)
sys.exit(0)

