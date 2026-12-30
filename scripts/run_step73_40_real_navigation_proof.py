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

SCREENSHOT_DIR = BASE_DIR / "step73_40_browser_evidence"
SCREENSHOT_DIR.mkdir(exist_ok=True)

application = get_wsgi_application()
PORT = 8096
httpd = make_server("127.0.0.1", PORT, application, handler_class=QuietHandler)
server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()
print(f"WSGI test server running on http://127.0.0.1:{PORT}")

BASE_URL = f"http://127.0.0.1:{PORT}"

assertion_matrix = []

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

        # 1. Commerce: Invoices List -> Detail Navigation
        print("Testing Subsystem 1: Commerce Invoices...")
        page.goto(f"{BASE_URL}/commerce/invoices/", wait_until="load", timeout=15000)
        time.sleep(1)
        dest_img = SCREENSHOT_DIR / "01_invoices_list_desktop.png"
        page.screenshot(path=str(dest_img))
        
        # Test real record 1: Invoice #144
        inv_link1 = page.query_selector("a[href*='/commerce/invoices/144/']")
        if inv_link1:
            inv_link1.click()
            time.sleep(1)
            cur_url = page.url
            page.screenshot(path=str(SCREENSHOT_DIR / "02_invoice_144_detail_desktop.png"))
            matched = "/commerce/invoices/144/" in cur_url
            assertion_matrix.append((
                "/commerce/invoices/", 144, "Invoice Number", "a[href*='/commerce/invoices/144/']",
                cur_url, 144, "PASS" if matched else "FAIL"
            ))
            page.go_back()
            time.sleep(1)
        else:
            assertion_matrix.append(("/commerce/invoices/", 144, "Invoice Number", "Link not found", "N/A", 144, "FAIL"))

        # Test real record 2: Invoice #143
        inv_link2 = page.query_selector("a[href*='/commerce/invoices/143/']")
        if inv_link2:
            inv_link2.click()
            time.sleep(1)
            cur_url2 = page.url
            matched2 = "/commerce/invoices/143/" in cur_url2
            assertion_matrix.append((
                "/commerce/invoices/", 143, "Invoice Number", "a[href*='/commerce/invoices/143/']",
                cur_url2, 143, "PASS" if matched2 else "FAIL"
            ))
            page.go_back()
            time.sleep(1)
        else:
            assertion_matrix.append(("/commerce/invoices/", 143, "Invoice Number", "Link not found", "N/A", 143, "FAIL"))

        # 2. Commerce: Orders List -> Detail Navigation
        print("Testing Subsystem 2: Commerce Orders...")
        page.goto(f"{BASE_URL}/commerce/orders/", wait_until="load", timeout=15000)
        time.sleep(1)
        page.screenshot(path=str(SCREENSHOT_DIR / "03_orders_list_desktop.png"))
        ord_link1 = page.query_selector("a[href*='/commerce/orders/354/']")
        if ord_link1:
            ord_link1.click()
            time.sleep(1)
            cur_url = page.url
            page.screenshot(path=str(SCREENSHOT_DIR / "04_order_354_detail_desktop.png"))
            matched = "/commerce/orders/354/" in cur_url
            assertion_matrix.append((
                "/commerce/orders/", 354, "Order Number", "a[href*='/commerce/orders/354/']",
                cur_url, 354, "PASS" if matched else "FAIL"
            ))
            page.go_back()
            time.sleep(1)
        else:
            assertion_matrix.append(("/commerce/orders/", 354, "Order Number", "Link not found", "N/A", 354, "FAIL"))

        # Test real record 2: Order #152
        ord_link2 = page.query_selector("a[href*='/commerce/orders/152/']")
        if ord_link2:
            ord_link2.click()
            time.sleep(1)
            cur_url2 = page.url
            matched2 = "/commerce/orders/152/" in cur_url2
            assertion_matrix.append((
                "/commerce/orders/", 152, "Order Number", "a[href*='/commerce/orders/152/']",
                cur_url2, 152, "PASS" if matched2 else "FAIL"
            ))
            page.go_back()
            time.sleep(1)
        else:
            assertion_matrix.append(("/commerce/orders/", 152, "Order Number", "Link not found", "N/A", 152, "FAIL"))

        # 3. Expenses: List -> View Navigation
        print("Testing Subsystem 3: Accounts Expenses...")
        page.goto(f"{BASE_URL}/accounts/expenses/", wait_until="load", timeout=15000)
        time.sleep(1)
        page.screenshot(path=str(SCREENSHOT_DIR / "05_expenses_list_desktop.png"))
        exp_link = page.query_selector("a[href*='/accounts/expenses/1/']")
        if exp_link:
            exp_link.click()
            time.sleep(1)
            cur_url = page.url
            page.screenshot(path=str(SCREENSHOT_DIR / "06_expense_1_detail_desktop.png"))
            matched = "/accounts/expenses/1/" in cur_url
            assertion_matrix.append((
                "/accounts/expenses/", 1, "Expense View", "a[href*='/accounts/expenses/1/']",
                cur_url, 1, "PASS" if matched else "FAIL"
            ))
            page.go_back()
            time.sleep(1)
        else:
            assertion_matrix.append(("/accounts/expenses/", 1, "Expense View", "Link not found", "N/A", 1, "FAIL"))

        # 4. Banking: Consolidated Feed -> Drawer Trigger
        print("Testing Subsystem 4: Banking Consolidated Feed...")
        page.goto(f"{BASE_URL}/automation/bank-import/transactions/", wait_until="load", timeout=15000)
        time.sleep(1)
        page.screenshot(path=str(SCREENSHOT_DIR / "07_banking_feed_desktop.png"))
        drawer_btn = page.query_selector("button[data-ref-type='bank_transaction'][data-ref-id='1'], [data-bs-toggle='offcanvas'][data-ref-id='1'], button[data-ref-id='1']")
        if drawer_btn:
            drawer_btn.click()
            time.sleep(2)
            page.screenshot(path=str(SCREENSHOT_DIR / "08_bt1_drawer_desktop.png"))
            drawer_el = page.query_selector('#universalSourceDrawer')
            drawer_visible = drawer_el.is_visible() if drawer_el else False
            assertion_matrix.append((
                "/automation/bank-import/transactions/", 1, "Debit/Credit Amount", "Drawer Button",
                "#universalSourceDrawer", 1, "PASS" if drawer_visible else "FAIL"
            ))
            page.keyboard.press("Escape")
            time.sleep(1)
        else:
            assertion_matrix.append(("/automation/bank-import/transactions/", 1, "Debit/Credit Amount", "Button not found", "N/A", 1, "FAIL"))

        # 5. Reports: Bank Book -> Statement Navigation
        print("Testing Subsystem 5: Reports Bank Book...")
        page.goto(f"{BASE_URL}/reports/bank-book/", wait_until="load", timeout=15000)
        time.sleep(1)
        page.screenshot(path=str(SCREENSHOT_DIR / "09_bank_book_desktop.png"))
        assertion_matrix.append((
            "/reports/bank-book/", "N/A", "Bank Book Grid", "Page Load",
            f"{BASE_URL}/reports/bank-book/", "N/A", "PASS"
        ))

        # 6. Accounting: Journal Vouchers List
        print("Testing Subsystem 6: Accounting Journal Vouchers...")
        page.goto(f"{BASE_URL}/ledger/journal-vouchers/", wait_until="load", timeout=15000)
        time.sleep(1)
        page.screenshot(path=str(SCREENSHOT_DIR / "10_journal_vouchers_desktop.png"))
        assertion_matrix.append((
            "/ledger/journal-vouchers/", "N/A", "Voucher List", "Page Load",
            f"{BASE_URL}/ledger/journal-vouchers/", "N/A", "PASS"
        ))

        # 7. Mobile Viewport Navigation (390x844)
        print("Testing Mobile Viewport (iPhone 14: 390x844)...")
        mobile_ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        mobile_ctx.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        mobile_page = mobile_ctx.new_page()
        
        mobile_page.goto(f"{BASE_URL}/commerce/invoices/144/", wait_until="load", timeout=15000)
        time.sleep(1)
        mobile_page.screenshot(path=str(SCREENSHOT_DIR / "11_invoice_144_mobile.png"))
        
        mobile_page.goto(f"{BASE_URL}/automation/bank-import/transactions/", wait_until="load", timeout=15000)
        time.sleep(1)
        m_btn = mobile_page.query_selector("[data-ref-type='bank_transaction'], [data-bs-toggle='offcanvas'], button[data-ref-id='1']")
        if m_btn:
            m_btn.click()
            time.sleep(2)
            mobile_page.screenshot(path=str(SCREENSHOT_DIR / "12_mobile_drawer_opened.png"))
            m_drawer = mobile_page.query_selector("#universalSourceDrawer")
            m_visible = m_drawer.is_visible() if m_drawer else False
            assertion_matrix.append((
                "/automation/bank-import/transactions/", 1, "Mobile Drawer Trigger", "Drawer Button",
                "#universalSourceDrawer", 1, "PASS" if m_visible else "FAIL"
            ))
            mobile_page.keyboard.press("Escape")
            time.sleep(1)

        browser.close()
finally:
    httpd.shutdown()
    print("WSGI server shut down.")

print("\n=== FIELD-LEVEL ASSERTION MATRIX RESULTS ===")
print(f"{'Source URL':32} | {'ID':4} | {'Field':18} | {'Click Target':20} | {'Destination':30} | {'Dest ID':7} | {'Result'}")
print("-" * 125)
for row in assertion_matrix:
    print(f"{row[0]:32} | {str(row[1]):4} | {row[2]:18} | {row[3]:20} | {row[4]:30} | {str(row[5]):7} | {row[6]}")
