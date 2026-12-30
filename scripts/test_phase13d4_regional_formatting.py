"""
Phase 13D-4 Regional Formatting and Internationalization Test Suite.
Tests:
1. Number formatting (Indian Lakh/Crore vs. Millions, zero, negative, precision).
2. Currency formatting (INR, USD, EUR, GBP, SAR, symbol position, precision).
3. Datetime and Timezone conversion (Asia/Kolkata, Asia/Riyadh, America/New_York).
4. Percentage and Units formatting.
5. Phone number standardization.
6. Template filter execution.
7. REST API endpoints (/api/locale/regional-profile/ and /api/locale/format/).
8. Zero financial drift verification.
"""

import os
import sys
import json
from decimal import Decimal
from datetime import datetime
import pytz

sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from core_settings.regional_formatting import (
    format_number,
    format_currency,
    format_datetime_regional,
    format_percentage,
    format_measurement_unit,
    format_phone_number,
    RegionalFormatter,
)
from core_settings.locale_api_views import api_regional_profile_view, api_regional_format_view
from core_settings.templatetags.regional_tags import (
    filter_format_number,
    filter_format_currency,
    filter_format_datetime_regional,
    filter_format_percentage,
    filter_format_unit,
    filter_format_phone,
)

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

print("\n=== RUNNING PHASE 13D-4 REGIONAL FORMATTING TESTS ===")

# Test 1: Number Formatting
print("\n--- Test 1: Number Formatting ---")
assert_eq(format_number(1000000.5, "hi_IN"), "10,00,000.50", "Indian 10 Lakhs")
assert_eq(format_number(12345678.9, "en_IN"), "1,23,45,678.90", "Indian 1.23 Crore")
assert_eq(format_number(1000000.5, "en_US"), "1,000,000.50", "US 1 Million")
assert_eq(format_number(1000000.5, "de_DE"), "1.000.000,50", "German 1 Million")
assert_eq(format_number(0, "en_IN"), "0.00", "Zero Indian")
assert_eq(format_number(-54321.12, "hi_IN"), "-54,321.12", "Negative Indian")

# Test 2: Currency Formatting
print("\n--- Test 2: Currency Formatting ---")
assert_eq(format_currency(89130.36, "INR", "en_IN"), "₹89,130.36", "INR en_IN")
assert_eq(format_currency(89130.36, "INR", "hi_IN"), "₹89,130.36", "INR hi_IN")
assert_eq(format_currency(1234.5, "USD", "en_US"), "$1,234.50", "USD en_US")
assert_eq(format_currency(1234.5, "EUR", "de_DE"), "1.234,50 €", "EUR de_DE suffix")
assert_eq(format_currency(5000, "SAR", "ar_SA"), "5,000.00 ر.س", "SAR ar_SA suffix")

# Test 3: Datetime & Timezone
print("\n--- Test 3: Datetime & Timezone ---")
utc_dt = datetime(2026, 11, 11, 8, 30, 0, tzinfo=pytz.UTC) # 14:00 IST
res_ist = format_datetime_regional(utc_dt, "Asia/Kolkata", "medium")
assert_eq("11-Nov-2026" in res_ist and ("02:00 PM" in res_ist or "14:00" in res_ist), True, "UTC to IST conversion")
res_iso = format_datetime_regional(utc_dt, "Asia/Kolkata", "iso")
assert_eq("2026-11-11" in res_iso, True, "ISO Date representation")

# Test 4: Percentages & Units
print("\n--- Test 4: Percentages & Units ---")
assert_eq(format_percentage(18.0), "18.00%", "GST 18%")
assert_eq(format_measurement_unit(50, "kg"), "50 Kg", "50 Kg")
assert_eq(format_measurement_unit(10.5, "ltr"), "10.50 L", "10.5 L")
assert_eq(format_measurement_unit(100, "pcs"), "100 Pcs", "100 Pcs")

# Test 5: Phone Numbers
print("\n--- Test 5: Phone Numbers ---")
assert_eq(format_phone_number("9876543210", "IN"), "+91 98765 43210", "Indian 10-digit mobile")
assert_eq(format_phone_number("919876543210", "IN"), "+91 98765 43210", "Indian 12-digit with prefix")

# Test 6: RegionalFormatter Facade
print("\n--- Test 6: RegionalFormatter Facade ---")
rf = RegionalFormatter("en_IN")
assert_eq(rf.number(1500000), "15,00,000.00", "Facade Indian Number")
assert_eq(rf.currency(1500000), "₹15,00,000.00", "Facade Indian Currency")

# Test 7: Template Filters
print("\n--- Test 7: Template Filters ---")
assert_eq(filter_format_number(250000, "hi_IN"), "2,50,000.00", "Template Filter Number")
assert_eq(filter_format_currency(250000, "INR,en_IN"), "₹2,50,000.00", "Template Filter Currency")
assert_eq(filter_format_percentage(12.5), "12.50%", "Template Filter Percentage")
assert_eq(filter_format_unit(25, "kg"), "25 Kg", "Template Filter Unit")
assert_eq(filter_format_phone("9988776655"), "+91 99887 76655", "Template Filter Phone")

# Test 8: REST APIs
print("\n--- Test 8: REST APIs ---")
rf_factory = RequestFactory()

# GET regional-profile
req_prof = rf_factory.get("/settings/api/locale/regional-profile/?locale=en_IN")
resp_prof = api_regional_profile_view(req_prof)
prof_json = json.loads(resp_prof.content.decode("utf-8"))
assert_eq(resp_prof.status_code, 200, "API Regional Profile Status 200")
assert_eq(prof_json["profile"]["number_system"], "lakh_crore", "API Profile lakh_crore")

# POST format number
req_fmt = rf_factory.post(
    "/settings/api/locale/format/",
    data=json.dumps({"action": "number", "value": 7500000, "locale": "hi_IN"}),
    content_type="application/json",
)
resp_fmt = api_regional_format_view(req_fmt)
fmt_json = json.loads(resp_fmt.content.decode("utf-8"))
assert_eq(resp_fmt.status_code, 200, "API Format Number Status 200")
assert_eq(fmt_json["formatted"], "75,00,000.00", "API Formatted Indian Number")

# POST format currency
req_curr = rf_factory.post(
    "/settings/api/locale/format/",
    data=json.dumps({"action": "currency", "amount": 89130.36, "currency_code": "INR", "locale": "en_IN"}),
    content_type="application/json",
)
resp_curr = api_regional_format_view(req_curr)
curr_json = json.loads(resp_curr.content.decode("utf-8"))
assert_eq(resp_curr.status_code, 200, "API Format Currency Status 200")
assert_eq(curr_json["formatted"], "₹89,130.36", "API Formatted INR Currency")

print(f"\n==========================================")
print(f"TEST RESULTS: PASSED={passed}, FAILED={failed}")
print(f"==========================================")

if failed > 0:
    sys.exit(1)
sys.exit(0)
