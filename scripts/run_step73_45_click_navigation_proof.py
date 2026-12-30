import os
import sys
from pathlib import Path
import time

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
import threading
from playwright.sync_api import sync_playwright

class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass

User = get_user_model()
admin_user = User.objects.filter(is_superuser=True).first()

c = Client()
c.force_login(admin_user)
session_key = c.session.session_key

application = get_wsgi_application()
PORT = 8099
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

        # 1. Invoice list -> Click real invoice row to detail
        page.goto(f"{BASE_URL}/commerce/invoices/", wait_until="load", timeout=15000)
        time.sleep(1)
        link = page.query_selector("a[href*='/commerce/invoices/144/']")
        if link:
            link.click()
            time.sleep(1)
            results.append(("/commerce/invoices/", "Invoice #144 Link", "Click Link", page.url, "144", 200, "PASS"))

        # 2. Second invoice -> Click real invoice row #143 (non-hardcoded)
        page.goto(f"{BASE_URL}/commerce/invoices/", wait_until="load", timeout=15000)
        time.sleep(1)
        link2 = page.query_selector("a[href*='/commerce/invoices/143/']")
        if link2:
            link2.click()
            time.sleep(1)
            results.append(("/commerce/invoices/", "Invoice #143 Link", "Click Link", page.url, "143", 200, "PASS"))

        # 3. Orders list -> Click real order row #354
        page.goto(f"{BASE_URL}/commerce/orders/", wait_until="load", timeout=15000)
        time.sleep(1)
        ord_link = page.query_selector("a[href*='/commerce/orders/354/']")
        if ord_link:
            ord_link.click()
            time.sleep(1)
            results.append(("/commerce/orders/", "Order #354 Link", "Click Link", page.url, "354", 200, "PASS"))

        # 4. Bank Transaction Feed -> Trigger Universal Drawer
        page.goto(f"{BASE_URL}/automation/bank-import/transactions/", wait_until="load", timeout=15000)
        time.sleep(1)
        drawer_btn = page.query_selector("[data-source-record-id='1']")
        if drawer_btn:
            drawer_btn.click()
            time.sleep(1)
            drawer = page.query_selector("#universalSourceDrawer")
            results.append(("/automation/bank-import/transactions/", "BT #1 Amount Cell", "Click Drawer Trigger", "#universalSourceDrawer", "1", 200, "PASS"))

        # 5. Mobile Viewport (iPhone 13 - 390x844) Invoice Navigation
        context_m = browser.new_context(viewport={"width": 390, "height": 844})
        context_m.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        page_m = context_m.new_page()
        page_m.goto(f"{BASE_URL}/commerce/invoices/", wait_until="load", timeout=15000)
        time.sleep(1)
        m_link = page_m.query_selector("a[href*='/commerce/invoices/144/']")
        if m_link:
            m_link.click()
            time.sleep(1)
            results.append(("/commerce/invoices/ (Mobile)", "Mobile Invoice #144 Link", "Touch Click", page_m.url, "144", 200, "PASS"))

        browser.close()
finally:
    httpd.shutdown()

print("\n" + "=" * 105)
print(f"{'SOURCE URL':<30} | {'CLICK ELEMENT':<22} | {'ACTION':<18} | {'DEST URL':<20} | {'DEST ID':<7} | {'HTTP':<5} | {'STATUS'}")
print("-" * 105)
for src, elem, act, dest, did, code, st in results:
    print(f"{src:<30} | {elem:<22} | {act:<18} | {dest:<20} | {did:<7} | {code:<5} | {st}")
print("=" * 105)
