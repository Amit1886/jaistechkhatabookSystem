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

from wsgiref.simple_server import make_server, WSGIRequestHandler
from django.core.wsgi import get_wsgi_application
from django.contrib.auth import get_user_model
from django.test.client import Client
from playwright.sync_api import sync_playwright

class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()

c = Client()
c.force_login(shadab)
session_key = c.session.session_key

SCREENSHOT_DIR = BASE_DIR / "step73_5_browser_evidence"
SCREENSHOT_DIR.mkdir(exist_ok=True)

application = get_wsgi_application()
PORT = 8098
httpd = make_server("127.0.0.1", PORT, application, handler_class=QuietHandler)
server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()
print(f"WSGI test server running on http://127.0.0.1:{PORT}")

BASE_URL = f"http://127.0.0.1:{PORT}"

PAGES_TO_CAPTURE = [
    ("step73_5_01_statement_upload", f"{BASE_URL}/automation/bank-import/upload/", "Bank Statement Upload Console"),
    ("step73_5_02_brs_provisional_variance", f"{BASE_URL}/automation/bank-import/brs/", "BRS Statement (₹227,110.25 Variance)"),
    ("step73_5_03_reconciliation_workspace", f"{BASE_URL}/automation/bank-import/reconcile/", "Bank Reconciliation Workspace"),
    ("step73_5_04_txn_evidence_review_4500", f"{BASE_URL}/automation/bank-import/reconcile/1/action/", "Transaction #1 Evidence Review (₹4,500)"),
    ("step73_5_05_opening_balances_audit", f"{BASE_URL}/automation/bank-import/opening-balances/", "Opening Balances Console (Evidence Pending)"),
    ("step73_5_06_dashboard_classified_blocked", f"{BASE_URL}/automation/bank-import/", "Connected Dashboard (Source Classification & Close BLOCKED)"),
]

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # 1. Desktop context
        desktop_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        desktop_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        page = desktop_ctx.new_page()

        for filename, url, label in PAGES_TO_CAPTURE:
            resp = page.goto(url, wait_until="load")
            time.sleep(0.4)
            out_path = SCREENSHOT_DIR / f"{filename}_desktop.png"
            page.screenshot(path=str(out_path), full_page=True)
            print(f"Desktop: Saved {out_path.name}")

        desktop_ctx.close()

        # 2. Mobile context
        mob_ctx = browser.new_context(viewport={"width": 375, "height": 667}, is_mobile=True)
        mob_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        mob_page = mob_ctx.new_page()

        for filename, url, label in PAGES_TO_CAPTURE:
            mob_page.goto(url, wait_until="load")
            time.sleep(0.4)
            out_path = SCREENSHOT_DIR / f"{filename}_mobile.png"
            mob_page.screenshot(path=str(out_path), full_page=True)
            print(f"Mobile: Saved {out_path.name}")

        mob_ctx.close()
        browser.close()

finally:
    httpd.shutdown()
    print("WSGI server shutdown successfully.")
