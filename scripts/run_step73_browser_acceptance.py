import os
import sys
import threading
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from wsgiref.simple_server import make_server
from django.core.wsgi import get_wsgi_application
from django.contrib.auth import get_user_model
from django.test.client import Client
from playwright.sync_api import sync_playwright

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()

c = Client()
c.force_login(shadab)
session_key = c.session.session_key

SCREENSHOT_DIR = BASE_DIR / "step73_browser_evidence"
SCREENSHOT_DIR.mkdir(exist_ok=True)

PORT = 8081

from django.core.servers.basehttp import WSGIRequestHandler

class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass

app = get_wsgi_application()
httpd = make_server('127.0.0.1', PORT, app, handler_class=QuietHandler)

server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()
print(f"WSGI server running on http://127.0.0.1:{PORT}")

BASE_URL = f"http://127.0.0.1:{PORT}"

PAGES_TO_VERIFY = [
    ("step73_01_connected_dashboard", f"{BASE_URL}/automation/bank-import/", "OpenMoney-Style Banking Dashboard"),
    ("step73_02_connected_accounts", f"{BASE_URL}/automation/bank-import/accounts/", "Connected Bank Accounts List"),
    ("step73_03_connect_wizard", f"{BASE_URL}/automation/bank-import/connect/", "Connect New Bank Wizard"),
    ("step73_04_import_statement", f"{BASE_URL}/automation/bank-import/upload/", "Bank Statement Import Upload"),
    ("step73_05_consolidated_txns", f"{BASE_URL}/automation/bank-import/transactions/", "Consolidated Transactions Feed"),
    ("step73_06_reconcile_workspace", f"{BASE_URL}/automation/bank-import/reconcile/", "Bank Reconciliation Workspace"),
    ("step73_07_gateway_reconciliation", f"{BASE_URL}/automation/bank-import/gateway-reconciliation/", "Payment Gateway Settlement Reconciliation"),
    ("step73_08_opening_balances", f"{BASE_URL}/automation/bank-import/opening-balances/", "Bank Opening Balances Console"),
    ("step73_09_sync_center_logs", f"{BASE_URL}/automation/bank-import/sync-history/", "Bank Sync Center & Logs"),
    ("step73_10_brs_reconciliation", f"{BASE_URL}/automation/bank-import/brs/", "Bank Reconciliation Statement (BRS)"),
    ("step73_11_financial_close", f"{BASE_URL}/ledger/financial-close/", "Financial Close Control Center"),
]

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
        )

        # 1. Desktop context (1440x900)
        desktop_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        desktop_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        page = desktop_ctx.new_page()

        print("\n--- CAPTURING STEP 73 DESKTOP SCREENSHOTS (1440x900) ---")
        for filename, url, label in PAGES_TO_VERIFY:
            print(f"Visiting: {url} ({label})")
            resp = page.goto(url, wait_until="load")
            time.sleep(0.5)
            out_path = SCREENSHOT_DIR / f"{filename}_desktop.png"
            page.screenshot(path=str(out_path), full_page=True)
            print(f"  -> HTTP {resp.status if resp else 'NO_RESP'}, Saved {out_path.name}")

        desktop_ctx.close()

        # 2. Mobile context (375x667)
        mob_ctx = browser.new_context(viewport={"width": 375, "height": 667}, is_mobile=True)
        mob_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        m_page = mob_ctx.new_page()

        print("\n--- CAPTURING STEP 73 MOBILE SCREENSHOTS (375x667) ---")
        for filename, url, label in PAGES_TO_VERIFY:
            print(f"Visiting mobile: {url} ({label})")
            resp = m_page.goto(url, wait_until="load")
            time.sleep(0.5)
            out_path = SCREENSHOT_DIR / f"{filename}_mobile.png"
            m_page.screenshot(path=str(out_path), full_page=True)
            print(f"  -> HTTP {resp.status if resp else 'NO_RESP'}, Saved {out_path.name}")

        mob_ctx.close()
        browser.close()
        print("\nAll 22 browser screenshots successfully captured!")

finally:
    httpd.shutdown()
    httpd.server_close()
    print("Server stopped.")
