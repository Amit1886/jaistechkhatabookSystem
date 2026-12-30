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
shadab = User.objects.filter(username="Shadab").first() or User.objects.first()

c = Client()
c.force_login(shadab)
session_key = c.session.session_key

SCREENSHOT_DIR = BASE_DIR / "step73_39_browser_evidence"
SCREENSHOT_DIR.mkdir(exist_ok=True)

application = get_wsgi_application()
PORT = 8099
httpd = make_server("127.0.0.1", PORT, application, handler_class=QuietHandler)
server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()
print(f"WSGI test server running on http://127.0.0.1:{PORT}")

BASE_URL = f"http://127.0.0.1:{PORT}"

PAGES_TO_VERIFY = [
    ("01_consolidated_bank_feed", f"{BASE_URL}/automation/bank-import/transactions/"),
    ("02_bank_book", f"{BASE_URL}/reports/bank-book/"),
    ("03_cash_book", f"{BASE_URL}/reports/cash-book/"),
    ("04_journal_vouchers", f"{BASE_URL}/ledger/journal-vouchers/"),
    ("05_commerce_invoices", f"{BASE_URL}/commerce/invoices/"),
    ("06_expense_list", f"{BASE_URL}/accounts/expenses/"),
    ("07_commerce_payments", f"{BASE_URL}/commerce/payments/"),
]

results = []

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # 1. Desktop context
        desktop_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        desktop_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        page = desktop_ctx.new_page()

        for slug, url in PAGES_TO_VERIFY:
            print(f"Loading {slug} ({url})...")
            try:
                page.goto(url, wait_until="load", timeout=15000)
                time.sleep(1)
                dest = SCREENSHOT_DIR / f"{slug}_desktop.png"
                page.screenshot(path=str(dest))
                print(f"Desktop: Saved {dest.name}")
                results.append((f"Desktop {slug}", True))
            except Exception as e:
                print(f"Desktop error on {slug}: {e}")
                results.append((f"Desktop {slug}", False))

        # Test Drawer Opening on Bank Feed
        print("Testing Universal Clickable Drawer on Consolidated Feed...")
        try:
            page.goto(f"{BASE_URL}/automation/bank-import/transactions/", wait_until="load", timeout=15000)
            time.sleep(1)
            btn = page.query_selector("[data-ref-type='bank_transaction'], [data-bs-toggle='offcanvas']")
            if btn:
                btn.click()
                time.sleep(2)
                drawer_dest = SCREENSHOT_DIR / "08_interactive_drawer_opened_desktop.png"
                page.screenshot(path=str(drawer_dest))
                print(f"Saved drawer screenshot: {drawer_dest.name}")
                results.append(("Interactive Drawer Opened", True))
                page.keyboard.press("Escape")
                time.sleep(1)
            else:
                print("No clickable trigger button found on page.")
                results.append(("Interactive Drawer Trigger", False))
        except Exception as e:
            print(f"Drawer test error: {e}")
            results.append(("Interactive Drawer Opened", False))

        # 2. Mobile Viewport (iPhone 14)
        mobile_ctx = browser.new_context(
            viewport={"width": 390, "height": 844},
            is_mobile=True,
            has_touch=True
        )
        mobile_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        mobile_page = mobile_ctx.new_page()

        for slug, url in PAGES_TO_VERIFY[:3]:
            try:
                mobile_page.goto(url, wait_until="load", timeout=15000)
                time.sleep(1)
                dest = SCREENSHOT_DIR / f"{slug}_mobile.png"
                mobile_page.screenshot(path=str(dest))
                print(f"Mobile: Saved {dest.name}")
                results.append((f"Mobile {slug}", True))
            except Exception as e:
                print(f"Mobile error on {slug}: {e}")
                results.append((f"Mobile {slug}", False))

        browser.close()
finally:
    httpd.shutdown()
    print("WSGI server shutdown successfully.")

print("\n=== BROWSER VERIFICATION SUMMARY ===")
for test, status in results:
    print(f"[{'PASS' if status else 'FAIL'}] {test}")
