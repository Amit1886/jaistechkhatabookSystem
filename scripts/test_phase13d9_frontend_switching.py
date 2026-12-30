"""
E2E Frontend Live Language Switching & Portal Rendering Verification Test.
Tests live switching across English, Hindi, Marathi, and Gujarati:
1. Verifies language selector dropdown in base_ui.html has en, hi, mr, gu.
2. Simulates POST to /i18n/setlang/ for all 4 languages.
3. Tests session/cookie persistence.
4. Renders base_ui and sidebar in all 4 languages and asserts translated output.
5. Tests rendering of representative portal views in all 4 languages.
"""

import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.test import Client, RequestFactory
from django.contrib.auth import get_user_model
from django.template import Context, Template
from django.utils import translation
from core.templatetags.enterprise_navigation import enterprise_navigation

User = get_user_model()

def test_language_selector_options():
    print("\n--- Test 1: Language Selector Dropdown ---")
    factory = RequestFactory()
    request = factory.get("/")
    template = Template("{% include 'core/_language_selector.html' %}")
    rendered = template.render(Context({"request": request, "LANGUAGE_CODE": "en"}))
    assert 'value="en"' in rendered, "Missing 'en' in selector"
    assert 'value="hi"' in rendered, "Missing 'hi' in selector"
    assert 'value="mr"' in rendered, "Missing 'mr' in selector"
    assert 'value="gu"' in rendered, "Missing 'gu' in selector"
    print("PASS: Language selector exposes English, Hindi, Marathi, and Gujarati.")

def test_live_language_switching_session_cookie():
    print("\n--- Test 2: Live Switching via /i18n/setlang/ ---")
    client = Client()
    for code, expected_name in [("hi", "हिन्दी"), ("mr", "मराठी"), ("gu", "ગુજરાતી"), ("en", "English")]:
        resp = client.post("/i18n/setlang/", {"language": code, "next": "/"}, follow=True)
        assert resp.status_code == 200, f"Failed POST for {code}"
        assert client.cookies.get("django_language").value == code, f"Cookie not set for {code}"
        print(f"PASS: Switched to {code} ({expected_name}), cookie set to {client.cookies.get('django_language').value}.")

def test_enterprise_navigation_rendering():
    print("\n--- Test 3: Enterprise Navigation Sidebar Rendering Across 4 Languages ---")
    user = User.objects.filter(is_superuser=True).first()
    factory = RequestFactory()

    translations_expected = {
        "en": {
            "Company Overview": "Company Overview",
            "Transactions": "Transactions",
            "Sales & Billing": "Sales & Billing",
            "CRM Dashboard": "CRM Dashboard"
        },
        "hi": {
            "Company Overview": "कंपनी अवलोकन",
            "Transactions": "लेन-देन",
            "Sales & Billing": "बिक्री और बिलिंग",
            "CRM Dashboard": "सीआरएम डैशबोर्ड"
        },
        "mr": {
            "Company Overview": "कंपनी विहंगावलोकन",
            "Transactions": "व्यवहार",
            "Sales & Billing": "विक्री आणि बिलिंग",
            "CRM Dashboard": "सीआरएम डॅशबोर्ड"
        },
        "gu": {
            "Company Overview": "કંપની ઝાંખી",
            "Transactions": "વ્યવહારો",
            "Sales & Billing": "વેચાણ અને બિલિંગ",
            "CRM Dashboard": "સીઆરએમ ડેશબોર્ડ"
        }
    }

    for lang, expected_labels in translations_expected.items():
        with translation.override(lang):
            request = factory.get("/")
            request.user = user
            categories = enterprise_navigation({"request": request})
            cat_map = {c["label"]: c for c in categories}
            item_labels = set()
            for c in categories:
                for item in c["items"]:
                    item_labels.add(item["label"])

            for eng_term, expected_trans in expected_labels.items():
                if expected_trans in item_labels or expected_trans in cat_map:
                    print(f"[{lang.upper()}] Verified '{eng_term}' -> '{expected_trans}'")
                else:
                    raise AssertionError(f"[{lang.upper()}] Failed to find '{expected_trans}' in navigation!")
    print("PASS: Enterprise navigation successfully rendered in all 4 languages.")

def test_portal_views_rendering():
    print("\n--- Test 4: Portal Rendering with Language Context ---")
    client = Client()
    user = User.objects.filter(is_superuser=True).first()
    client.force_login(user)

    test_endpoints = [
        ("/", "Root / Dashboard"),
        ("/settings/language-readiness/", "Global Language Readiness Hub"),
        ("/settings/translations/", "Translation Factory"),
        ("/company/", "Company Overview")
    ]

    for lang in ["en", "hi", "mr", "gu"]:
        client.post("/i18n/setlang/", {"language": lang, "next": "/"})
        for url, name in test_endpoints:
            resp = client.get(url, follow=True)
            assert resp.status_code == 200, f"Failed to get {url} in {lang}"
            print(f"[{lang.upper()}] {name} ({url}) rendered successfully (HTTP 200).")
    print("PASS: Portal rendering passed across all 4 languages.")

if __name__ == "__main__":
    test_language_selector_options()
    test_live_language_switching_session_cookie()
    test_enterprise_navigation_rendering()
    test_portal_views_rendering()
    print("\nALL PHASE 13D-9 FRONTEND SWITCHING TESTS PASSED (4/4)!")
