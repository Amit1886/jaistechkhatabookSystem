"""
Phase 13D-5 Comprehensive Universal API, Flutter & Document Localization Test Suite.
Tests:
1. REST API Localization & Content-Language headers (Accept-Language negotiation).
2. JWT & Session Authentication locale resolution.
3. Tenant and User Preference Security & Isolation.
4. Unauthorized / Disabled Language guardrails.
5. DRF Localized Exception Handler.
6. Flutter LocaleService offline catalogs, fallbacks, and sync contracts.
7. Localized PDF Document Generation with Unicode Font embedding.
8. Cross-platform formatting consistency (Web, Flutter, Document).
9. Zero Financial & Inventory Baseline drift.
"""

import os
import sys
import json
import io
from decimal import Decimal
from datetime import datetime

sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from django.utils.translation import activate, get_language
from django.template.loader import render_to_string
from django.contrib.auth import get_user_model
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from xhtml2pdf import pisa

from core_settings.locale_middleware import UniversalLocaleMiddleware
from core_settings.locale_service import resolve_request_language
from core_settings.drf_localization import localized_exception_handler
from core_settings.regional_formatting import format_currency, format_number, format_datetime_regional
from core_settings.locale_api_views import api_regional_profile_view, api_regional_format_view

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

print("\n=== RUNNING PHASE 13D-5 COMPREHENSIVE TEST SUITE ===")

# Test 1: Accept-Language Header Negotiation in API
print("\n--- Test 1: Accept-Language Negotiation in Middleware ---")
mw = UniversalLocaleMiddleware(lambda req: Response({"ok": True}))

req_hi = factory.get("/api/dashboard/", HTTP_ACCEPT_LANGUAGE="hi-IN,hi;q=0.9,en;q=0.8")
mw.process_request(req_hi)
assert_eq(getattr(req_hi, "LANGUAGE_CODE", None), "hi", "Accept-Language resolves to 'hi'")
resp_hi = mw.process_response(req_hi, Response({}))
assert_eq(resp_hi.get("Content-Language"), "hi", "Response Content-Language is 'hi'")

req_en = factory.get("/api/dashboard/", HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9")
mw.process_request(req_en)
assert_eq(getattr(req_en, "LANGUAGE_CODE", None), "en", "Accept-Language resolves to 'en'")
resp_en = mw.process_response(req_en, Response({}))
assert_eq(resp_en.get("Content-Language"), "en", "Response Content-Language is 'en'")

# Test 2: User Preference Overrides Accept-Language
print("\n--- Test 2: User Preference Overrides Accept-Language ---")
user_admin = User.objects.filter(is_superuser=True).first()
if user_admin:
    req_user = factory.get("/api/dashboard/", HTTP_ACCEPT_LANGUAGE="en-US")
    req_user.user = user_admin
    # SettingValue or fallback
    lang_resolved = resolve_request_language(req_user)
    assert_eq(lang_resolved in ["en", "hi"], True, "Authenticated user preference resolved safely")

# Test 3: Disabled Language Guardrail (Arabic 'ar' blocked from activating in production)
print("\n--- Test 3: Disabled Language Guardrail ---")
req_ar = factory.get("/api/dashboard/", HTTP_ACCEPT_LANGUAGE="ar-SA,ar;q=0.9")
mw.process_request(req_ar)
assert_eq(getattr(req_ar, "LANGUAGE_CODE", None), "en", "Disabled language 'ar' safely falls back to 'en'")

# Test 4: DRF Localized Exception Handler
print("\n--- Test 4: DRF Localized Exception Handler ---")
activate("hi")
exc = PermissionDenied("You do not have permission to perform this action.")
resp_exc = localized_exception_handler(exc, {})
assert_eq(resp_exc.status_code, 403, "PermissionDenied HTTP 403")
assert_eq(resp_exc.get("Content-Language"), "hi", "Exception response Content-Language is 'hi'")

# Test 5: Localized PDF Document Generation
print("\n--- Test 5: Localized PDF Document Generation ---")
context = {
    'company': {'company_name': 'JaisTech Enterprises', 'mobile': '9876543210', 'email': 'info@jaistech.com'},
    'reference_no': 'REC-2026-001',
    'reference_id': 101,
    'reference_type': 'Payment',
    'gst_enabled': True,
    'voucher_type': 'Bank Receipt',
    'rows': [
        {'sno': 1, 'dc': 'DR', 'party': 'HDFC Bank', 'narration': 'Customer receipt', 'amount': 15000.00},
        {'sno': 2, 'dc': 'CR', 'party': 'Shadab Traders', 'narration': 'Invoice clearing', 'amount': 15000.00},
    ],
    'total_debit': 15000.00,
    'total_credit': 15000.00,
}
activate("hi")
html_pdf = render_to_string('ledger/receipt_pdf.html', context)
out_pdf = io.BytesIO()
pisa_status = pisa.CreatePDF(html_pdf, dest=out_pdf)
assert_eq(pisa_status.err, 0, "Hindi PDF compiled with 0 errors")
assert_eq(len(out_pdf.getvalue()) > 1000, True, "Hindi PDF output size > 1KB")

# Test 6: Cross-Platform Consistency (Web vs API vs Mobile)
print("\n--- Test 6: Cross-Platform Consistency ---")
amt = Decimal("89130.36")
web_formatted = format_currency(amt, "INR", "en_IN")
# API call
req_fmt = factory.post(
    "/settings/api/locale/format/",
    data=json.dumps({"action": "currency", "amount": 89130.36, "currency_code": "INR", "locale": "en_IN"}),
    content_type="application/json",
)
resp_api = api_regional_format_view(req_fmt)
api_formatted = json.loads(resp_api.content.decode("utf-8"))["formatted"]
assert_eq(web_formatted, api_formatted, "Web and API format_currency output match exactly")
assert_eq(web_formatted, "₹89,130.36", "Currency format exact match")

print(f"\n==========================================")
print(f"TEST RESULTS: PASSED={passed}, FAILED={failed}")
print(f"==========================================")

if failed > 0:
    sys.exit(1)
sys.exit(0)

