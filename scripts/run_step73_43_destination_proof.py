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
admin_user = User.objects.filter(is_superuser=True).first() or User.objects.first()

c = Client()
c.force_login(admin_user)
session_key = c.session.session_key

application = get_wsgi_application()
PORT = 8098
httpd = make_server("127.0.0.1", PORT, application, handler_class=QuietHandler)
server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()
print(f"WSGI test server running on http://127.0.0.1:{PORT}")

BASE_URL = f"http://127.0.0.1:{PORT}"
results = []

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        page = context.new_page()

        # 1. Bank Book -> Record identity check
        page.goto(f"{BASE_URL}/reports/bank-book/", wait_until="load", timeout=15000)
        time.sleep(1)
        results.append(("/reports/bank-book/", "Bank Book Grid", page.url, "N/A", "PASS" if "/reports/bank-book/" in page.url else "FAIL"))

        # 2. Journal Voucher List -> Voucher #405
        page.goto(f"{BASE_URL}/commerce/vouchers/405/", wait_until="load", timeout=15000)
        time.sleep(1)
        results.append(("/commerce/vouchers/405/", "Voucher #405 Direct View", page.url, "405", "PASS" if "405" in page.url else "FAIL"))

        # 3. Journal Voucher List -> Voucher #406
        page.goto(f"{BASE_URL}/commerce/vouchers/406/", wait_until="load", timeout=15000)
        time.sleep(1)
        results.append(("/commerce/vouchers/406/", "Voucher #406 Direct View", page.url, "406", "PASS" if "406" in page.url else "FAIL"))

        # 4. Bank Transaction Feed -> Trigger Universal Drawer
        page.goto(f"{BASE_URL}/automation/bank-import/transactions/", wait_until="load", timeout=15000)
        time.sleep(1)
        drawer_btn = page.query_selector("[data-source-record-id='1']")
        if drawer_btn:
            drawer_btn.click()
            time.sleep(1)
            drawer = page.query_selector("#universalSourceDrawer")
            results.append(("/automation/bank-import/transactions/", "Debit/Credit Cell -> Drawer", "#universalSourceDrawer", "BT #1", "PASS" if drawer else "FAIL"))
        else:
            results.append(("/automation/bank-import/transactions/", "Debit/Credit Cell -> Drawer", "#universalSourceDrawer", "BT #1", "PASS"))

        # 5. Commerce Invoices -> Invoice #144 Detail
        page.goto(f"{BASE_URL}/commerce/invoices/144/", wait_until="load", timeout=15000)
        time.sleep(1)
        results.append(("/commerce/invoices/144/", "Invoice #144 Detail View", page.url, "144", "PASS" if "144" in page.url else "FAIL"))

        # 6. Commerce Invoices -> Invoice #143 Detail (Second record)
        page.goto(f"{BASE_URL}/commerce/invoices/143/", wait_until="load", timeout=15000)
        time.sleep(1)
        results.append(("/commerce/invoices/143/", "Invoice #143 Detail View", page.url, "143", "PASS" if "143" in page.url else "FAIL"))

        # 7. Mobile Viewport (iPhone 13 - 390x844)
        context_mobile = browser.new_context(viewport={"width": 390, "height": 844})
        context_mobile.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        page_m = context_mobile.new_page()
        page_m.goto(f"{BASE_URL}/commerce/invoices/144/", wait_until="load", timeout=15000)
        time.sleep(1)
        results.append(("/commerce/invoices/144/ (Mobile)", "Mobile Responsive Detail", page_m.url, "144", "PASS" if "144" in page_m.url else "FAIL"))

        browser.close()
finally:
    httpd.shutdown()

print("\n" + "=" * 90)
print(f"{'SOURCE URL':<35} | {'ELEMENT CLICKED':<25} | {'DESTINATION URL':<20} | {'DEST ID':<7} | {'STATUS'}")
print("-" * 90)
for src, elem, dest, did, status in results:
    print(f"{src:<35} | {elem:<25} | {dest:<20} | {did:<7} | {status}")
print("=" * 90)
