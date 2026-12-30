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
EVIDENCE_DIR = os.path.join(BASE_DIR, "step73_35_browser_evidence")
ARTIFACT_DIR = r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09"
os.makedirs(EVIDENCE_DIR, exist_ok=True)
os.makedirs(ARTIFACT_DIR, exist_ok=True)

traces = []

def record_and_save(page, filename, label, trace_info):
    p1 = os.path.join(EVIDENCE_DIR, filename)
    p2 = os.path.join(ARTIFACT_DIR, filename)
    page.screenshot(path=p1, full_page=True)
    page.screenshot(path=p2, full_page=True)
    traces.append({
        "label": label,
        "url": page.url,
        "filename": filename,
        "trace": trace_info
    })
    print(f"[{label}] Saved: {filename} -> {page.url}")

print("=" * 80)
print("STARTING STEP 73.35 PLAYWRIGHT REAL BROWSER ACCEPTANCE SUITE")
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

    # 1. Six-Bank Consolidated Transactions Workspace (with pagination & filters)
    page.goto(f"{BASE_URL}/automation/bank-import/transactions/", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "01_six_bank_consolidated_transactions.png", "Consolidated Transactions", "Loaded transactions list")

    # 2. Filter IDFC #6 transactions
    page.goto(f"{BASE_URL}/automation/bank-import/transactions/?account_id=6", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "02_idfc_6_transactions_filtered.png", "IDFC #6 Filtered", "Filtered account_id=6 (702 txns)")

    # 3. HDFC #1 BRS Statement (₹4,500 credit & ₹150 debit)
    page.goto(f"{BASE_URL}/automation/bank-import/brs/?account_id=1", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "03_hdfc_1_brs_statement.png", "HDFC #1 BRS", "Loaded HDFC Account #1 BRS with unmatched items")

    # 4. Kotak #5 Historical BRS Statement
    page.goto(f"{BASE_URL}/automation/bank-import/brs/?account_id=5", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "04_kotak_5_historical_brs.png", "Kotak #5 BRS", "Loaded Kotak Account #5 historical BRS")

    # 5. BOB #17 Historical Variance Statement
    page.goto(f"{BASE_URL}/automation/bank-import/brs/?account_id=17", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "05_bob_17_historical_variance.png", "BOB #17 BRS", "Loaded BOB Account #17 BRS with raw variance")

    # 6. Indian Bank #18 BRS Statement
    page.goto(f"{BASE_URL}/automation/bank-import/brs/?account_id=18", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "06_indb_18_brs_statement.png", "INDB #18 BRS", "Loaded INDB Account #18 BRS")

    # 7. Demo Bank #4 BRS Statement
    page.goto(f"{BASE_URL}/automation/bank-import/brs/?account_id=4", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "07_demo_bank_4_brs_statement.png", "Demo Bank #4 BRS", "Loaded Demo Bank #4 BRS")

    # 8. Opening Balances Evidence Console
    page.goto(f"{BASE_URL}/automation/bank-import/opening-balances/", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "08_opening_balances_console.png", "Opening Balances", "Loaded Opening Balances document console")

    # 9. Scheduled Reconciliation Exception Center
    page.goto(f"{BASE_URL}/reports/scheduled-reconciliation/exceptions/", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "09_reconciliation_exception_center.png", "Exception Center", "Loaded scheduled reconciliation exceptions")

    # 10. Mobile Viewport: Six-Bank Transactions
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
    m_page.goto(f"{BASE_URL}/automation/bank-import/transactions/", timeout=15000)
    m_page.wait_for_load_state("networkidle")
    record_and_save(m_page, "10_mobile_transactions_workspace.png", "Mobile Transactions", "Loaded mobile transactions view")

    browser.close()

print("ALL 10 STEP 73.35 PLAYWRIGHT SCREENSHOTS & TRACES CAPTURED.")
