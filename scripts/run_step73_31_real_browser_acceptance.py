import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.db import SessionStore
from django.conf import settings
from playwright.sync_api import sync_playwright

User = get_user_model()
shadab = User.objects.get(username="Shadab")
admin = User.objects.get(username="admin")

def make_session_cookie(user):
    session = SessionStore()
    session[django.contrib.auth.SESSION_KEY] = str(user.pk)
    session[django.contrib.auth.BACKEND_SESSION_KEY] = 'django.contrib.auth.backends.ModelBackend'
    session[django.contrib.auth.HASH_SESSION_KEY] = user.get_session_auth_hash()
    session.save()
    return session.session_key

shadab_cookie = make_session_cookie(shadab)
admin_cookie = make_session_cookie(admin)

BASE_URL = "http://127.0.0.1:8080"
EVIDENCE_DIR = os.path.join(BASE_DIR, "step73_31_browser_evidence")
ARTIFACT_DIR = r"C:\Users\hp\.gemini\antigravity\brain\a59a9ea5-9fac-4246-ba83-8d28d5111124"
os.makedirs(EVIDENCE_DIR, exist_ok=True)
os.makedirs(ARTIFACT_DIR, exist_ok=True)

def save_both(page, filename, label):
    p1 = os.path.join(EVIDENCE_DIR, filename)
    p2 = os.path.join(ARTIFACT_DIR, filename)
    page.screenshot(path=p1, full_page=True)
    page.screenshot(path=p2, full_page=True)
    print(f"[{label}] Saved: {filename}")

print("=" * 80)
print("STARTING STEP 73.31 REAL PLAYWRIGHT BROWSER ACCEPTANCE SUITE")
print("=" * 80)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)

    # ---------------------------------------------------------
    # Context 1: Shadab (Maker)
    # ---------------------------------------------------------
    context_shadab = browser.new_context(
        viewport={"width": 1400, "height": 900},
        base_url=BASE_URL,
    )
    context_shadab.add_cookies([{
        "name": settings.SESSION_COOKIE_NAME,
        "value": shadab_cookie,
        "domain": "127.0.0.1",
        "path": "/",
        "httpOnly": True,
        "secure": False,
    }])
    page_shadab = context_shadab.new_page()

    # 1. Bank Transaction #24 Kundali 360
    print("[1/7] BT24 Kundali 360 (Shadab)...")
    page_shadab.goto(f"{BASE_URL}/transactions/24/360/?type=bank_transaction")
    page_shadab.wait_for_load_state("networkidle")
    save_both(page_shadab, "01_bt24_transaction_360_kundali.png", "BT24 Kundali 360")

    # 2. GL Correction Preview Maker View
    print("[2/7] GL Correction Preview Maker View (Shadab)...")
    page_shadab.goto(f"{BASE_URL}/automation/bank-import/transactions/24/gl-correction/")
    page_shadab.wait_for_load_state("networkidle")
    save_both(page_shadab, "02_gl_correction_preview_maker_view.png", "GL Correction Preview Maker View")

    # 3. Expense 14 Payee Assignment View
    print("[3/7] Expense #14 Detail View (Shadab)...")
    page_shadab.goto(f"{BASE_URL}/accounts/expenses/14/view/")
    page_shadab.wait_for_load_state("networkidle")
    save_both(page_shadab, "03_expense_14_payee_assignment_closure.png", "Expense 14 Payee Assignment Closure")

    # 4. Expense List View with Payee column
    print("[4/7] Expense List View (Shadab)...")
    page_shadab.goto(f"{BASE_URL}/accounts/expenses/")
    page_shadab.wait_for_load_state("networkidle")
    save_both(page_shadab, "04_expense_list_payee_column_audit.png", "Expense List Payee Audit")

    # ---------------------------------------------------------
    # Context 2: Admin (Checker)
    # ---------------------------------------------------------
    context_admin = browser.new_context(
        viewport={"width": 1400, "height": 900},
        base_url=BASE_URL,
    )
    context_admin.add_cookies([{
        "name": settings.SESSION_COOKIE_NAME,
        "value": admin_cookie,
        "domain": "127.0.0.1",
        "path": "/",
        "httpOnly": True,
        "secure": False,
    }])
    page_admin = context_admin.new_page()

    # 5. GL Correction View as Checker
    print("[5/7] GL Correction View as Checker (admin)...")
    page_admin.goto(f"{BASE_URL}/automation/bank-import/transactions/24/gl-correction/")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "05_gl_correction_checker_approved_view.png", "GL Correction Checker Approved View")

    # 6. Trial Balance Stability Proof
    print("[6/7] Trial Balance Stability Proof...")
    page_admin.goto(f"{BASE_URL}/reports/trial-balance/")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "06_trial_balance_stability_proof.png", "Trial Balance Stability Proof")

    # 7. Balance Sheet Stability Proof
    print("[7/7] Balance Sheet Stability Proof...")
    page_admin.goto(f"{BASE_URL}/reports/balance-sheet/")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "07_balance_sheet_stability_proof.png", "Balance Sheet Stability Proof")

    browser.close()
    print("=" * 80)
    print("ALL PLAYWRIGHT SCREENSHOTS CAPTURED SUCCESSFULLY!")
    print("=" * 80)
