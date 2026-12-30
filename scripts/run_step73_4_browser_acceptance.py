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

SCREENSHOT_DIR = BASE_DIR / "step73_4_browser_evidence"
SCREENSHOT_DIR.mkdir(exist_ok=True)

application = get_wsgi_application()
PORT = 8094
httpd = make_server("127.0.0.1", PORT, application, handler_class=QuietHandler)
server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()
print(f"WSGI test server running on http://127.0.0.1:{PORT}")

BASE_URL = f"http://127.0.0.1:{PORT}"

PAGES_TO_VERIFY = [
    ("step73_4_01_statement_upload", f"{BASE_URL}/automation/bank-import/upload/", "Bank Statement Upload & Account Selection"),
    ("step73_4_02_brs_statement", f"{BASE_URL}/automation/bank-import/brs/", "BRS Statement (PROVISIONAL — EVIDENCE REQUIRED)"),
    ("step73_4_03_reconciliation_center", f"{BASE_URL}/automation/bank-import/reconcile/", "Bank Reconciliation Center"),
    ("step73_4_04_txn_evidence_review", f"{BASE_URL}/automation/bank-import/reconcile/1/action/", "Transaction #1 Evidence Review (₹4,500)"),
    ("step73_4_05_opening_balances", f"{BASE_URL}/automation/bank-import/opening-balances/", "Opening Balances Console (Evidence Pending)"),
    ("step73_4_06_dashboard_classified", f"{BASE_URL}/automation/bank-import/", "Connected Dashboard (Classified Balances & BLOCKED State)"),
]

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # 1. DESKTOP (1440x900)
        desktop_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        desktop_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        page = desktop_ctx.new_page()

        print("\n--- CAPTURING DESKTOP SCREENSHOTS (1440x900) ---")
        for filename, url, label in PAGES_TO_VERIFY:
            print(f"Visiting desktop: {url} ({label})")
            resp = page.goto(url, wait_until="load")
            time.sleep(0.5)
            out_path = SCREENSHOT_DIR / f"{filename}_desktop.png"
            page.screenshot(path=str(out_path), full_page=True)
            print(f"  -> HTTP {resp.status if resp else 'NO_RESP'}, Saved {out_path.name}")

        desktop_ctx.close()

        # 2. MOBILE (375x667)
        mob_ctx = browser.new_context(viewport={"width": 375, "height": 667}, is_mobile=True)
        mob_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        mob_page = mob_ctx.new_page()

        print("\n--- CAPTURING MOBILE SCREENSHOTS (375x667) ---")
        for filename, url, label in PAGES_TO_VERIFY:
            print(f"Visiting mobile: {url} ({label})")
            resp = mob_page.goto(url, wait_until="load")
            time.sleep(0.5)
            out_path = SCREENSHOT_DIR / f"{filename}_mobile.png"
            mob_page.screenshot(path=str(out_path), full_page=True)
            print(f"  -> HTTP {resp.status if resp else 'NO_RESP'}, Saved {out_path.name}")

        mob_ctx.close()
        browser.close()

    print("\nPlaywright screenshot capture completed successfully.")

finally:
    httpd.shutdown()
    print("WSGI server stopped.")
