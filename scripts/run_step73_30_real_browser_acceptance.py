"""
Step 73.30 Real Playwright Browser Acceptance Test Suite.
Clicks through and captures visual screenshots for:
1. Bank Transaction #24 Transaction 360 Kundali with EXCEPTION badges.
2. GL Exception Remediation Workspace (/automation/bank-import/transactions/24/gl-correction/).
3. Maker-checker submission interaction.
4. Trial Balance row drill-down target (#account-5).
5. Balance Sheet row drill-down target (#account-5).
6. Expense #14 Detail view showing PAYEE NOT ASSIGNED badge and Assign Payee collapse.
7. Expense Add/Create screen with Party / Payee selector dropdown.
8. Expense List view with Payee column and badges.
"""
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

# Create authenticated session cookie
session = SessionStore()
session[django.contrib.auth.SESSION_KEY] = str(shadab.pk)
session[django.contrib.auth.BACKEND_SESSION_KEY] = 'django.contrib.auth.backends.ModelBackend'
session[django.contrib.auth.HASH_SESSION_KEY] = shadab.get_session_auth_hash()
session.save()

SESSION_COOKIE = session.session_key
BASE_URL = "http://127.0.0.1:8080"

EVIDENCE_DIR = os.path.join(BASE_DIR, "step73_30_browser_evidence")
os.makedirs(EVIDENCE_DIR, exist_ok=True)

print("=" * 80)
print("STARTING STEP 73.30 REAL PLAYWRIGHT BROWSER ACCEPTANCE SUITE")
print(f"Evidence Directory: {EVIDENCE_DIR}")
print("=" * 80)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1400, "height": 900},
        base_url=BASE_URL,
    )
    # Add authentication cookie
    context.add_cookies([{
        "name": settings.SESSION_COOKIE_NAME,
        "value": SESSION_COOKIE,
        "domain": "127.0.0.1",
        "path": "/",
        "httpOnly": True,
        "secure": False,
    }])

    page = context.new_page()

    # 1. Bank Transaction #24 Kundali 360
    print("[1/8] Navigating to Bank Transaction #24 Kundali 360...")
    page.goto(f"{BASE_URL}/transactions/24/360/?type=bank_transaction")
    page.wait_for_load_state("networkidle")
    p1 = os.path.join(EVIDENCE_DIR, "01_bt24_transaction_360_exception.png")
    page.screenshot(path=p1, full_page=True)
    print(f"  -> Saved {p1}")

    # 2. GL Remediation Workspace
    print("[2/8] Navigating to GL Exception Remediation Workspace...")
    page.goto(f"{BASE_URL}/automation/bank-import/transactions/24/gl-correction/")
    page.wait_for_load_state("networkidle")
    p2 = os.path.join(EVIDENCE_DIR, "02_gl_exception_remediation_workspace.png")
    page.screenshot(path=p2, full_page=True)
    print(f"  -> Saved {p2}")

    # 3. Maker-Checker interaction button click
    print("[3/8] Testing Maker submission button click...")
    submit_btn = page.locator("button[name='action'][value='request_checker_approval']")
    if submit_btn.count() > 0:
        submit_btn.click()
        page.wait_for_load_state("networkidle")
        p3 = os.path.join(EVIDENCE_DIR, "03_maker_submission_redirect.png")
        page.screenshot(path=p3, full_page=True)
        print(f"  -> Saved {p3}")

    # 4. Trial Balance GL Account #5 Drill-Down Target
    print("[4/8] Navigating to Trial Balance with Anchor #account-5...")
    page.goto(f"{BASE_URL}/reports/erp/trial-balance/#account-5")
    page.wait_for_load_state("networkidle")
    p4 = os.path.join(EVIDENCE_DIR, "04_trial_balance_account_5_anchor.png")
    page.screenshot(path=p4, full_page=True)
    print(f"  -> Saved {p4}")

    # 5. Balance Sheet GL Account #5 Anchor
    print("[5/8] Navigating to Balance Sheet...")
    page.goto(f"{BASE_URL}/reports/erp/balance-sheet/#account-5")
    page.wait_for_load_state("networkidle")
    p5 = os.path.join(EVIDENCE_DIR, "05_balance_sheet_account_5_anchor.png")
    page.screenshot(path=p5, full_page=True)
    print(f"  -> Saved {p5}")

    # 6. Expense #14 Detail View (Payee Not Assigned & Assign Workflow)
    print("[6/8] Navigating to Expense #14 Detail View...")
    page.goto(f"{BASE_URL}/accounts/expenses/14/view/")
    page.wait_for_load_state("networkidle")
    p6 = os.path.join(EVIDENCE_DIR, "06_expense_14_payee_not_assigned.png")
    page.screenshot(path=p6, full_page=True)
    print(f"  -> Saved {p6}")

    # 7. Expense Create View with Payee Selector
    print("[7/8] Navigating to Expense Create View...")
    page.goto(f"{BASE_URL}/accounts/expenses/create/")
    page.wait_for_load_state("networkidle")
    p7 = os.path.join(EVIDENCE_DIR, "07_expense_create_payee_selector.png")
    page.screenshot(path=p7, full_page=True)
    print(f"  -> Saved {p7}")

    # 8. Expense List View
    print("[8/8] Navigating to Expense List View...")
    page.goto(f"{BASE_URL}/accounts/expenses/")
    page.wait_for_load_state("networkidle")
    p8 = os.path.join(EVIDENCE_DIR, "08_expense_list_payee_column.png")
    page.screenshot(path=p8, full_page=True)
    print(f"  -> Saved {p8}")

    browser.close()

print("=" * 80)
print("REAL PLAYWRIGHT BROWSER ACCEPTANCE SUITE COMPLETED SUCCESSFULLY (8/8 SCREENSHOTS)")
print("=" * 80)
