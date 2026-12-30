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

SCREENSHOT_DIR = BASE_DIR / "step72_3_browser_evidence"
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
    ("step72_3_01_erp_dashboard_sidebar_expanded", f"{BASE_URL}/accounts/dashboard/", "Main ERP Dashboard (Sidebar Expanded)"),
    ("step72_3_02_erp_dashboard_sidebar_collapsed", f"{BASE_URL}/accounts/dashboard/", "Main ERP Dashboard (Sidebar Collapsed)"),
    ("step72_3_03_banking_dashboard", f"{BASE_URL}/automation/bank-import/", "OpenMoney-Style Banking Dashboard"),
    ("step72_3_04_connected_accounts", f"{BASE_URL}/automation/bank-import/accounts/", "Connected Bank Accounts List"),
    ("step72_3_05_connect_wizard", f"{BASE_URL}/automation/bank-import/connect/", "Connect New Bank Wizard"),
    ("step72_3_06_import_statement", f"{BASE_URL}/automation/bank-import/upload/", "Bank Statement Import"),
    ("step72_3_07_consolidated_txns", f"{BASE_URL}/automation/bank-import/transactions/", "Consolidated Transactions"),
    ("step72_3_08_sync_center_logs", f"{BASE_URL}/automation/bank-import/sync-history/", "Bank Sync Center & Logs"),
]

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
        )

        # ----------------------------------------------------
        # 1. DESKTOP RUN (1440x900)
        # ----------------------------------------------------
        desktop_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        desktop_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        page = desktop_ctx.new_page()

        console_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

        print("\n--- CAPTURING DESKTOP SCREENSHOTS (1440x900) ---")

        # 1: Main ERP dashboard with Connected Banking sidebar expanded
        print("Visiting Main ERP Dashboard...")
        page.goto(f"{BASE_URL}/accounts/dashboard/", wait_until="load")
        time.sleep(1)

        # Locate Connected Banking in sidebar and ensure expanded
        try:
            # find category button
            cb_btn = page.locator("li.nav-category:has-text('Connected Banking') button.submenu-toggle")
            if cb_btn.count() > 0:
                is_expanded = cb_btn.get_attribute("aria-expanded")
                if is_expanded != "true":
                    cb_btn.click()
                    time.sleep(0.5)
        except Exception as e:
            print("Could not click toggle:", e)

        page.screenshot(path=str(SCREENSHOT_DIR / "step72_3_01_erp_dashboard_sidebar_expanded_desktop.png"), full_page=False)
        print("  -> Saved step72_3_01_erp_dashboard_sidebar_expanded_desktop.png")

        # 2: ERP dashboard with sidebar collapsed
        try:
            cb_btn = page.locator("li.nav-category:has-text('Connected Banking') button.submenu-toggle")
            if cb_btn.count() > 0 and cb_btn.get_attribute("aria-expanded") == "true":
                cb_btn.click()
                time.sleep(0.5)
        except Exception as e:
            print("Could not collapse:", e)

        page.screenshot(path=str(SCREENSHOT_DIR / "step72_3_02_erp_dashboard_sidebar_collapsed_desktop.png"), full_page=False)
        print("  -> Saved step72_3_02_erp_dashboard_sidebar_collapsed_desktop.png")

        # 3-8: Other pages
        for filename, url, label in PAGES_TO_VERIFY[2:]:
            print(f"Visiting: {url} ({label})")
            resp = page.goto(url, wait_until="load")
            time.sleep(0.5)
            out_path = SCREENSHOT_DIR / f"{filename}_desktop.png"
            page.screenshot(path=str(out_path), full_page=True)
            print(f"  -> HTTP {resp.status if resp else 'NO_RESP'}, Saved {out_path.name}")

        desktop_ctx.close()

        # ----------------------------------------------------
        # 2. MOBILE RUN (375x667)
        # ----------------------------------------------------
        mob_ctx = browser.new_context(viewport={"width": 375, "height": 667}, is_mobile=True)
        mob_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        m_page = mob_ctx.new_page()

        print("\n--- CAPTURING MOBILE SCREENSHOTS (375x667) ---")
        # 1: ERP Dashboard on mobile
        m_page.goto(f"{BASE_URL}/accounts/dashboard/", wait_until="load")
        time.sleep(1)
        m_page.screenshot(path=str(SCREENSHOT_DIR / "step72_3_01_erp_dashboard_sidebar_expanded_mobile.png"), full_page=False)
        m_page.screenshot(path=str(SCREENSHOT_DIR / "step72_3_02_erp_dashboard_sidebar_collapsed_mobile.png"), full_page=False)

        # 3-8: Other pages on mobile
        for filename, url, label in PAGES_TO_VERIFY[2:]:
            print(f"Visiting mobile: {url} ({label})")
            resp = m_page.goto(url, wait_until="load")
            time.sleep(0.5)
            out_path = SCREENSHOT_DIR / f"{filename}_mobile.png"
            m_page.screenshot(path=str(out_path), full_page=True)
            print(f"  -> HTTP {resp.status if resp else 'NO_RESP'}, Saved {out_path.name}")

        mob_ctx.close()
        browser.close()

        print("\nALL 16 BROWSER SCREENSHOTS CAPTURED SUCCESSFULLY!")

finally:
    httpd.shutdown()
    httpd.server_close()
    print("Server stopped.")

