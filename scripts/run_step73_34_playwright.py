import os
import sys

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.db import SessionStore
from playwright.sync_api import sync_playwright

User = get_user_model()
shadab = User.objects.get(username="Shadab")

def make_session_cookie(user):
    session = SessionStore()
    session[django.contrib.auth.SESSION_KEY] = str(user.pk)
    session[django.contrib.auth.BACKEND_SESSION_KEY] = 'django.contrib.auth.backends.ModelBackend'
    session[django.contrib.auth.HASH_SESSION_KEY] = user.get_session_auth_hash()
    session.save()
    return session.session_key

shadab_cookie = make_session_cookie(shadab)

BASE_URL = "http://127.0.0.1:8080"
EVIDENCE_DIR = os.path.join(BASE_DIR, "step73_34_browser_evidence")
ARTIFACT_DIR = r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09"
os.makedirs(EVIDENCE_DIR, exist_ok=True)
os.makedirs(ARTIFACT_DIR, exist_ok=True)

def save_evidence(page, filename, label):
    p1 = os.path.join(EVIDENCE_DIR, filename)
    p2 = os.path.join(ARTIFACT_DIR, filename)
    page.screenshot(path=p1, full_page=True)
    page.screenshot(path=p2, full_page=True)
    print(f"[{label}] Saved: {filename}")

print("=" * 80)
print("STARTING STEP 73.34 PLAYWRIGHT ACCEPTANCE SUITE")
print("=" * 80)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    context.add_cookies([
        {
            "name": "sessionid",
            "value": shadab_cookie,
            "domain": "127.0.0.1",
            "path": "/",
            "httpOnly": True,
            "secure": False,
            "sameSite": "Lax",
        }
    ])
    page = context.new_page()

    # 1. Kotak #5 BRS Statement
    page.goto(f"{BASE_URL}/automation/bank-import/brs/?account_id=5", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "01_kotak_5_brs_statement.png", "Kotak #5 BRS")

    # 2. Bank Reconciliation Workspace
    page.goto(f"{BASE_URL}/automation/bank-import/reconcile/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "02_bank_reconciliation_workspace.png", "Reconciliation Console")

    # 3. Opening Balances Management Console
    page.goto(f"{BASE_URL}/automation/bank-import/opening-balances/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "03_opening_balances_console.png", "Opening Balances Console")

    # 4. Bank Transaction #1 Detail (HDFC Unmatched Inflow)
    page.goto(f"{BASE_URL}/automation/bank-import/transactions/1/360/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "04_bt1_transaction_360_kundali.png", "BT1 Transaction 360")

    # 5. Bank Transaction #24 Detail (Kotak Matched Reclassified Inflow)
    page.goto(f"{BASE_URL}/automation/bank-import/transactions/24/360/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "05_bt24_transaction_360_kundali.png", "BT24 Transaction 360")

    # 6. Trial Balance Integrity
    page.goto(f"{BASE_URL}/reports/erp/trial-balance/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "06_trial_balance_balanced.png", "Trial Balance")

    # 7. Balance Sheet Continuity
    page.goto(f"{BASE_URL}/reports/erp/balance-sheet/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "07_balance_sheet_continuity.png", "Balance Sheet")

    browser.close()

print("ALL STEP 73.34 PLAYWRIGHT SCREENSHOTS CAPTURED SUCCESSFULLY.")
