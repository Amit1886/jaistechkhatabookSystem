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
EVIDENCE_DIR = os.path.join(BASE_DIR, "step73_36_browser_evidence")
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
print("STARTING STEP 73.36 PLAYWRIGHT ACCEPTANCE SUITE")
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

    # 1. IDFC Account Transaction Register with 702 tagged parser error records
    page.goto(f"{BASE_URL}/automation/bank-import/transactions/?account_id=6", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "01_idfc_account_transaction_register.png", "IDFC Register", "IDFC transactions view with 702 records")

    # 2. Transaction Detail showing audit metadata and parser error flag
    page.goto(f"{BASE_URL}/automation/bank-import/transactions/28/detail/", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "02_idfc_transaction_detail_audit_flag.png", "Txn 28 Detail", "Sample IDFC transaction detail showing PARSER_DEFECT_ZERO_AMOUNT")

    # 3. IDFC #6 BRS Statement showing zero amount isolation & provisional status
    page.goto(f"{BASE_URL}/automation/bank-import/brs/?account_id=6", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "03_idfc_brs_provisional_statement.png", "IDFC BRS", "IDFC BRS statement displaying PROVISIONAL — EVIDENCE REQUIRED")

    # 4. Opening Balances Management Console
    page.goto(f"{BASE_URL}/automation/bank-import/opening-balances/", timeout=15000)
    page.wait_for_load_state("networkidle")
    record_and_save(page, "04_opening_balances_console.png", "Opening Balances Console", "Opening balance documentary controls")

    # 5. Mobile Layout of IDFC Register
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
    m_page.goto(f"{BASE_URL}/automation/bank-import/transactions/?account_id=6", timeout=15000)
    m_page.wait_for_load_state("networkidle")
    record_and_save(m_page, "05_mobile_idfc_transaction_register.png", "Mobile IDFC", "Mobile responsive IDFC transaction register")

    browser.close()

print("ALL STEP 73.36 PLAYWRIGHT SCREENSHOTS & TRACES CAPTURED.")
