import os
import sys
import threading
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

SCREENSHOT_DIR = BASE_DIR / "step72_1_browser_evidence"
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

PAGES = [
    ("step72_1_01_connected_dashboard", f"{BASE_URL}/automation/bank-import/", "OpenMoney-Style Banking Dashboard"),
    ("step72_1_02_connected_accounts", f"{BASE_URL}/automation/bank-import/accounts/", "Connected Bank Accounts List"),
    ("step72_1_03_connect_wizard", f"{BASE_URL}/automation/bank-import/connect/", "Connect New Bank Wizard"),
    ("step72_1_04_import_statement", f"{BASE_URL}/automation/bank-import/upload/", "Bank Statement Import Upload"),
    ("step72_1_05_consolidated_txns", f"{BASE_URL}/automation/bank-import/transactions/", "Consolidated Transactions Stream"),
    ("step72_1_06_sync_center_logs", f"{BASE_URL}/automation/bank-import/sync-history/", "Bank Sync Center & Logs"),
    ("step72_1_07_brs_reconciliation", f"{BASE_URL}/automation/bank-import/brs/", "Bank Reconciliation Statement"),
    ("step72_1_08_gateway_reconciliation", f"{BASE_URL}/automation/bank-import/gateway-reconciliation/", "Payment Gateway Settlement Reconciliation"),
]

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
        )
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])

        page = context.new_page()

        print("\n--- CAPTURING DESKTOP SCREENSHOTS (1440x900) ---")
        for filename, url, label in PAGES:
            print(f"Visiting: {url} ({label})")
            resp = page.goto(url, wait_until="load", timeout=15000)
            status = resp.status if resp else "NO_RESP"
            print(f"  -> HTTP {status}")
            out_path = SCREENSHOT_DIR / f"{filename}_desktop.png"
            page.screenshot(path=str(out_path), full_page=True)
            print(f"  -> Saved {out_path.name}")

        context.close()

        print("\n--- CAPTURING MOBILE SCREENSHOTS (375x667) ---")
        mob_context = browser.new_context(viewport={"width": 375, "height": 667}, is_mobile=True)
        mob_context.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        mob_page = mob_context.new_page()

        for filename, url, label in PAGES:
            print(f"Visiting mobile: {url} ({label})")
            resp = mob_page.goto(url, wait_until="load", timeout=15000)
            status = resp.status if resp else "NO_RESP"
            print(f"  -> HTTP {status}")
            out_path = SCREENSHOT_DIR / f"{filename}_mobile.png"
            mob_page.screenshot(path=str(out_path), full_page=True)
            print(f"  -> Saved {out_path.name}")

        mob_context.close()
        browser.close()
        print("\nAll 16 browser screenshots successfully captured!")

finally:
    httpd.shutdown()
    httpd.server_close()
    print("Server stopped.")
