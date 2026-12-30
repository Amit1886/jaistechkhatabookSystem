import os
import sys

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
EVIDENCE_DIR = os.path.join(BASE_DIR, "step73_32_browser_evidence")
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
print("STARTING STEP 73.32 REAL PLAYWRIGHT BROWSER ACCEPTANCE SUITE")
print("=" * 80)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)

    # Context 1: Checker (admin) view of posted correction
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

    # 1. GL Correction Posted State & Audit Trail
    print("[1/8] GL Correction Posted State (admin)...")
    page_admin.goto(f"{BASE_URL}/automation/bank-import/transactions/24/gl-correction/")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "01_gl_correction_posted_audit_verified.png", "GL Correction Posted State")

    # 2. BT24 Transaction 360 Kundali View
    print("[2/8] BT24 Kundali 360 View...")
    page_admin.goto(f"{BASE_URL}/transactions/24/360/?type=bank_transaction")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "02_bt24_transaction_360_kundali.png", "BT24 Kundali 360")

    # 3. Trial Balance with Reclassification Lines
    print("[3/8] Trial Balance Statement...")
    page_admin.goto(f"{BASE_URL}/reports/erp/trial-balance/")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "03_trial_balance_reclassification_balanced.png", "Trial Balance Statement")

    # 4. Balance Sheet Statement
    print("[4/8] Balance Sheet Statement...")
    page_admin.goto(f"{BASE_URL}/reports/erp/balance-sheet/")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "04_balance_sheet_asset_continuity.png", "Balance Sheet Statement")

    # 5. Kotak BRS Statement View
    print("[5/8] Kotak BRS Statement (Account #5)...")
    page_admin.goto(f"{BASE_URL}/automation/bank-import/brs/?account_id=5")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "05_kotak_brs_statement_reconciliation.png", "Kotak BRS Statement")

    # 6. Bank Book Report
    print("[6/8] Bank Book Report...")
    page_admin.goto(f"{BASE_URL}/reports/bank-book/")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "06_bank_book_reclassification_view.png", "Bank Book Report")

    # 7. Expense 14 Detail View (Payee Not Assigned)
    print("[7/8] Expense #14 Detail View...")
    page_admin.goto(f"{BASE_URL}/accounts/expenses/14/view/")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "07_expense_14_payee_not_assigned.png", "Expense 14 Detail View")

    # 8. Expense List View (Dedicated Payee Column)
    print("[8/8] Expense List View...")
    page_admin.goto(f"{BASE_URL}/accounts/expenses/")
    page_admin.wait_for_load_state("networkidle")
    save_both(page_admin, "08_expense_list_payee_column.png", "Expense List View")

    browser.close()
    print("=" * 80)
    print("ALL STEP 73.32 PLAYWRIGHT SCREENSHOTS CAPTURED SUCCESSFULLY!")
    print("=" * 80)
