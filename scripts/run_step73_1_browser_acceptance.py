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

SCREENSHOT_DIR = BASE_DIR / "step73_1_browser_evidence"
SCREENSHOT_DIR.mkdir(exist_ok=True)

application = get_wsgi_application()
PORT = 8089
httpd = make_server("127.0.0.1", PORT, application, handler_class=QuietHandler)
server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()
print(f"WSGI test server running on http://127.0.0.1:{PORT}")

BASE_URL = f"http://127.0.0.1:{PORT}"

PAGES_TO_VERIFY = [
    ("step73_1_01_connected_dashboard", f"{BASE_URL}/automation/bank-import/", "Connected Multi-Bank Dashboard"),
    ("step73_1_02_connect_wizard_step1", f"{BASE_URL}/automation/bank-import/connect/?step=1", "Connect Wizard Step 1: Select Bank"),
    ("step73_1_03_connect_wizard_step2_demo", f"{BASE_URL}/automation/bank-import/connect/?step=2&bank_id=14", "Connect Wizard Step 2: Consent Artifact"),
    ("step73_1_04_connect_wizard_step4_active", f"{BASE_URL}/automation/bank-import/connect/?step=4&bank_id=14&conn_id=4", "Connect Wizard Step 4: Discovered & Verified"),
    ("step73_1_05_consolidated_transactions", f"{BASE_URL}/automation/bank-import/transactions/", "Consolidated Transactions Statement"),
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
        m_page = mob_ctx.new_page()

        print("\n--- CAPTURING MOBILE SCREENSHOTS (375x667) ---")
        for filename, url, label in PAGES_TO_VERIFY:
            print(f"Visiting mobile: {url} ({label})")
            resp = m_page.goto(url, wait_until="load")
            time.sleep(0.5)
            out_path = SCREENSHOT_DIR / f"{filename}_mobile.png"
            m_page.screenshot(path=str(out_path), full_page=True)
            print(f"  -> HTTP {resp.status if resp else 'NO_RESP'}, Saved {out_path.name}")

        mob_ctx.close()
        browser.close()

        print("\nALL STEP 73.1 SCREENSHOTS CAPTURED SUCCESSFULLY!")

finally:
    httpd.shutdown()
    httpd.server_close()
    print("Server stopped.")
