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
EVIDENCE_DIR = os.path.join(BASE_DIR, "step73_33_browser_evidence")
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
print("STARTING STEP 73.33 PLAYWRIGHT ACCEPTANCE SUITE")
print("=" * 80)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    
    # 1. Desktop Context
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

    # 1. Consolidated Bank Reconciliation Dashboard
    page.goto(f"{BASE_URL}/automation/bank-import/reconcile/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "01_consolidated_bank_reconciliation_dashboard.png", "Reconciliation Console")

    # 2. Six-Bank Accounts List & Mapping Matrix
    page.goto(f"{BASE_URL}/automation/bank-import/accounts/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "02_six_bank_accounts_and_mappings.png", "Six Bank Accounts List")

    # 3. Kotak #5 BRS Statement
    page.goto(f"{BASE_URL}/automation/bank-import/brs/?account_id=5", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "03_kotak_5_brs_statement.png", "Kotak #5 BRS")

    # 4. Opening Balances Management Console
    page.goto(f"{BASE_URL}/automation/bank-import/opening-balances/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "04_opening_balances_evidence_console.png", "Opening Balances")

    # 5. Bank Transaction #24 Transaction 360 Kundali
    page.goto(f"{BASE_URL}/automation/bank-import/transactions/24/360/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "05_bt24_transaction_360_kundali.png", "BT24 Transaction 360")

    # 6. GL Correction Preview / Immutability
    page.goto(f"{BASE_URL}/automation/bank-import/transactions/24/gl-correction/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "06_correction_voucher_406_immutability.png", "GL Correction Immutability")

    # 7. Trial Balance
    page.goto(f"{BASE_URL}/reports/erp/trial-balance/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "07_trial_balance_financial_integrity.png", "Trial Balance")

    # 8. Balance Sheet
    page.goto(f"{BASE_URL}/reports/erp/balance-sheet/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "08_balance_sheet_asset_continuity.png", "Balance Sheet")

    # 9. Bank Book Statement
    page.goto(f"{BASE_URL}/reports/bank-book/", timeout=15000)
    page.wait_for_load_state("networkidle")
    save_evidence(page, "09_bank_book_statement.png", "Bank Book")

    # 2. Mobile Context (Kotak BRS & Dashboard)
    mobile_ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    mobile_ctx.add_cookies([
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
    m_page = mobile_ctx.new_page()
    m_page.goto(f"{BASE_URL}/automation/bank-import/brs/?account_id=5", timeout=15000)
    m_page.wait_for_load_state("networkidle")
    save_evidence(m_page, "10_kotak_brs_mobile_view.png", "Mobile BRS")

    browser.close()

print("ALL PLAYWRIGHT SCREENSHOTS CAPTURED SUCCESSFULLY.")
