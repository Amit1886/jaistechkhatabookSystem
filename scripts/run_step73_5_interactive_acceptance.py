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
PORT = 8096
httpd = make_server("127.0.0.1", PORT, application, handler_class=QuietHandler)
server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()
print(f"WSGI test server running on http://127.0.0.1:{PORT}")

BASE_URL = f"http://127.0.0.1:{PORT}"
test_csv_path = str(BASE_DIR / "scripts" / "test_statement_step73_4.csv")

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ----------------------------------------------------
        # 1. DESKTOP INTERACTIVE STATEMENT UPLOAD WORKFLOW
        # ----------------------------------------------------
        desktop_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        desktop_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        page = desktop_ctx.new_page()

        print("\n--- STEP 1: VISIT STATEMENT UPLOAD PAGE ---")
        page.goto(f"{BASE_URL}/automation/bank-import/upload/", wait_until="load")
        time.sleep(0.5)
        page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_01_upload_initial_desktop.png"), full_page=True)
        print("  -> Saved step73_5_01_upload_initial_desktop.png")

        print("\n--- STEP 2: SELECT ACCOUNT & ATTACH CSV FILE ---")
        page.select_option("select[name='account']", value="1")
        page.set_input_files("input[name='file']", test_csv_path)
        time.sleep(0.5)
        page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_02_account_and_file_selected_desktop.png"), full_page=True)
        print("  -> Saved step73_5_02_account_and_file_selected_desktop.png")

        print("\n--- STEP 3: SUBMIT PREVIEW IMPORT ---")
        page.click("button[type='submit']")
        time.sleep(1.5)
        page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_03_preview_mapped_rows_desktop.png"), full_page=True)
        print("  -> Saved step73_5_03_preview_mapped_rows_desktop.png")

        print("\n--- STEP 4: CONFIRM IMPORT NOW (DUPLICATE DETECTION PROOF) ---")
        page.click("button[type='submit']:has-text('Import Now')")
        time.sleep(1.5)
        page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_04_import_result_logs_desktop.png"), full_page=True)
        print("  -> Saved step73_5_04_import_result_logs_desktop.png")

        print("\n--- STEP 5: VISIT BRS STATEMENT ---")
        page.goto(f"{BASE_URL}/automation/bank-import/brs/", wait_until="load")
        time.sleep(0.5)
        page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_05_brs_statement_desktop.png"), full_page=True)
        print("  -> Saved step73_5_05_brs_statement_desktop.png")

        print("\n--- STEP 6: VISIT RECONCILIATION CENTER ---")
        page.goto(f"{BASE_URL}/automation/bank-import/reconcile/", wait_until="load")
        time.sleep(0.5)
        page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_06_reconciliation_center_desktop.png"), full_page=True)
        print("  -> Saved step73_5_06_reconciliation_center_desktop.png")

        print("\n--- STEP 7: VISIT TXN EVIDENCE REVIEW FOR ₹4,500 ---")
        page.goto(f"{BASE_URL}/automation/bank-import/reconcile/1/action/", wait_until="load")
        time.sleep(0.5)
        page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_07_txn_evidence_review_desktop.png"), full_page=True)
        print("  -> Saved step73_5_07_txn_evidence_review_desktop.png")

        print("\n--- STEP 8: VISIT OPENING BALANCES CONSOLE ---")
        page.goto(f"{BASE_URL}/automation/bank-import/opening-balances/", wait_until="load")
        time.sleep(0.5)
        page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_08_opening_balances_desktop.png"), full_page=True)
        print("  -> Saved step73_5_08_opening_balances_desktop.png")

        print("\n--- STEP 9: VISIT CONNECTED DASHBOARD ---")
        page.goto(f"{BASE_URL}/automation/bank-import/", wait_until="load")
        time.sleep(0.5)
        page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_09_dashboard_desktop.png"), full_page=True)
        print("  -> Saved step73_5_09_dashboard_desktop.png")

        desktop_ctx.close()

        # ----------------------------------------------------
        # 2. MOBILE RESPONSIVENESS CAPTURE (375x667)
        # ----------------------------------------------------
        mob_ctx = browser.new_context(viewport={"width": 375, "height": 667}, is_mobile=True)
        mob_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        mob_page = mob_ctx.new_page()

        print("\n--- CAPTURING MOBILE SCREENSHOTS (375x667) ---")
        mob_page.goto(f"{BASE_URL}/automation/bank-import/upload/", wait_until="load")
        mob_page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_01_upload_mobile.png"), full_page=True)

        mob_page.goto(f"{BASE_URL}/automation/bank-import/brs/", wait_until="load")
        mob_page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_05_brs_mobile.png"), full_page=True)

        mob_page.goto(f"{BASE_URL}/automation/bank-import/", wait_until="load")
        mob_page.screenshot(path=str(SCREENSHOT_DIR / "step73_5_09_dashboard_mobile.png"), full_page=True)

        mob_ctx.close()
        browser.close()

    print("\nPlaywright interactive browser tests completed successfully.")

finally:
    httpd.shutdown()
    print("WSGI test server stopped.")
