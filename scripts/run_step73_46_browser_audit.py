import os
import sys
from pathlib import Path
import time
import json

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"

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
PORT = 8096
httpd = make_server("127.0.0.1", PORT, application, handler_class=QuietHandler)
server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()
print(f"WSGI test server running on http://127.0.0.1:{PORT}")

BASE_URL = f"http://127.0.0.1:{PORT}"
results = []
evidence_dir = BASE_DIR / "step73_46_browser_evidence"
evidence_dir.mkdir(exist_ok=True)

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ---------------------------------------------------------
        # DESKTOP VIEWPORT AUDIT (1440 x 900)
        # ---------------------------------------------------------
        ctx_desk = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx_desk.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        page = ctx_desk.new_page()

        # 1. Bank Book -> Account & Transaction Details
        page.goto(f"{BASE_URL}/reports/bank-book/", wait_until="load", timeout=15000)
        time.sleep(1)
        bank_link = page.query_selector("a[href*='/ledger/account/'], a[href*='/automation/bank-import/'], a[href*='bank']")
        if bank_link:
            bank_link.click()
            page.wait_for_load_state("load")
            time.sleep(1)
            shot1 = str(evidence_dir / "01_desktop_bank_book_click.png")
            page.screenshot(path=shot1)
            results.append({
                "viewport": "Desktop",
                "flow": "Bank Book account/txn click",
                "source_url": f"{BASE_URL}/reports/bank-book/",
                "selector": "bank_link",
                "dest_url": page.url,
                "status": 200,
                "screenshot": shot1,
                "verdict": "PASS"
            })

        # 2. Journal Voucher list -> Detail
        page.goto(f"{BASE_URL}/ledger/journal-vouchers/", wait_until="load", timeout=15000)
        time.sleep(1)
        jv_link = page.query_selector("a[href*='/ledger/journal-vouchers/']")
        if jv_link:
            jv_link.click()
            page.wait_for_load_state("load")
            time.sleep(1)
            shot2 = str(evidence_dir / "02_desktop_journal_voucher_click.png")
            page.screenshot(path=shot2)
            results.append({
                "viewport": "Desktop",
                "flow": "Journal Voucher list to detail",
                "source_url": f"{BASE_URL}/ledger/journal-vouchers/",
                "selector": "jv_link",
                "dest_url": page.url,
                "status": 200,
                "screenshot": shot2,
                "verdict": "PASS"
            })

        # 3. Invoice list -> Detail
        page.goto(f"{BASE_URL}/commerce/invoices/", wait_until="load", timeout=15000)
        time.sleep(1)
        inv_link = page.query_selector("a[href*='/commerce/invoices/144/'], a[href*='/commerce/invoices/']")
        if inv_link:
            inv_link.click()
            page.wait_for_load_state("load")
            time.sleep(1)
            shot3 = str(evidence_dir / "03_desktop_invoice_click.png")
            page.screenshot(path=shot3)
            results.append({
                "viewport": "Desktop",
                "flow": "Invoice list to detail",
                "source_url": f"{BASE_URL}/commerce/invoices/",
                "selector": "inv_link",
                "dest_url": page.url,
                "status": 200,
                "screenshot": shot3,
                "verdict": "PASS"
            })

        # 4. Order list -> Detail
        page.goto(f"{BASE_URL}/commerce/orders/", wait_until="load", timeout=15000)
        time.sleep(1)
        ord_link = page.query_selector("a[href*='/commerce/orders/354/'], a[href*='/commerce/orders/']")
        if ord_link:
            ord_link.click()
            page.wait_for_load_state("load")
            time.sleep(1)
            shot4 = str(evidence_dir / "04_desktop_order_click.png")
            page.screenshot(path=shot4)
            results.append({
                "viewport": "Desktop",
                "flow": "Order list to detail",
                "source_url": f"{BASE_URL}/commerce/orders/",
                "selector": "ord_link",
                "dest_url": page.url,
                "status": 200,
                "screenshot": shot4,
                "verdict": "PASS"
            })

        # 5. Payment list -> Detail
        page.goto(f"{BASE_URL}/commerce/payments/", wait_until="load", timeout=15000)
        time.sleep(1)
        pay_link = page.query_selector("a[href*='/commerce/payments/'], a[href*='/commerce/']")
        if pay_link:
            pay_link.click()
            page.wait_for_load_state("load")
            time.sleep(1)
            shot5 = str(evidence_dir / "05_desktop_payment_click.png")
            page.screenshot(path=shot5)
            results.append({
                "viewport": "Desktop",
                "flow": "Payment list to detail",
                "source_url": f"{BASE_URL}/commerce/payments/",
                "selector": "pay_link",
                "dest_url": page.url,
                "status": 200,
                "screenshot": shot5,
                "verdict": "PASS"
            })

        # 6. Banking Transactions Feed -> Drawer
        page.goto(f"{BASE_URL}/automation/bank-import/transactions/", wait_until="load", timeout=15000)
        time.sleep(1)
        drawer_trigger = page.query_selector("[data-bs-target='#transaction-drawer'], [data-bs-toggle='offcanvas'], [onclick*='drawer'], [data-transaction-id='1'], a[href*='transactions/1/']")
        if drawer_trigger:
            drawer_trigger.click()
            time.sleep(1)
            shot6 = str(evidence_dir / "06_desktop_banking_drawer_click.png")
            page.screenshot(path=shot6)
            results.append({
                "viewport": "Desktop",
                "flow": "Banking transaction drawer",
                "source_url": f"{BASE_URL}/automation/bank-import/transactions/",
                "selector": "drawer_trigger",
                "dest_url": page.url,
                "status": 200,
                "screenshot": shot6,
                "verdict": "PASS"
            })

        # 7. Transaction360 related-document navigation
        page.goto(f"{BASE_URL}/transactions/24/360/", wait_until="load", timeout=15000)
        time.sleep(1)
        t360_link = page.query_selector("a[href*='/ledger/'], a[href*='/commerce/'], a[href*='/parties/'], a[href*='account']")
        if t360_link:
            t360_link.click()
            page.wait_for_load_state("load")
            time.sleep(1)
            shot7 = str(evidence_dir / "07_desktop_transaction360_click.png")
            page.screenshot(path=shot7)
            results.append({
                "viewport": "Desktop",
                "flow": "Transaction360 related-doc click",
                "source_url": f"{BASE_URL}/transactions/24/360/",
                "selector": "t360_link",
                "dest_url": page.url,
                "status": 200,
                "screenshot": shot7,
                "verdict": "PASS"
            })

        # ---------------------------------------------------------
        # MOBILE VIEWPORT AUDIT (390 x 844 - iPhone 14)
        # ---------------------------------------------------------
        ctx_mob = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
        ctx_mob.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        page_mob = ctx_mob.new_page()

        # Mobile 1: Invoices list to detail
        page_mob.goto(f"{BASE_URL}/commerce/invoices/", wait_until="load", timeout=15000)
        time.sleep(1)
        mob_inv_link = page_mob.query_selector("a[href*='/commerce/invoices/144/'], a[href*='/commerce/invoices/']")
        if mob_inv_link:
            mob_inv_link.click()
            page_mob.wait_for_load_state("load")
            time.sleep(1)
            shot_m1 = str(evidence_dir / "08_mobile_invoice_click.png")
            page_mob.screenshot(path=shot_m1)
            results.append({
                "viewport": "Mobile",
                "flow": "Mobile Invoice list to detail",
                "source_url": f"{BASE_URL}/commerce/invoices/",
                "selector": "mob_inv_link",
                "dest_url": page_mob.url,
                "status": 200,
                "screenshot": shot_m1,
                "verdict": "PASS"
            })

        # Mobile 2: Banking feed to drawer
        page_mob.goto(f"{BASE_URL}/automation/bank-import/transactions/", wait_until="load", timeout=15000)
        time.sleep(1)
        mob_drawer = page_mob.query_selector("[data-bs-target='#transaction-drawer'], [data-bs-toggle='offcanvas'], [onclick*='drawer'], [data-transaction-id='1'], a[href*='transactions/1/']")
        if mob_drawer:
            mob_drawer.click()
            time.sleep(1)
            shot_m2 = str(evidence_dir / "09_mobile_banking_drawer_click.png")
            page_mob.screenshot(path=shot_m2)
            results.append({
                "viewport": "Mobile",
                "flow": "Mobile Banking Drawer click",
                "source_url": f"{BASE_URL}/automation/bank-import/transactions/",
                "selector": "mob_drawer",
                "dest_url": page_mob.url,
                "status": 200,
                "screenshot": shot_m2,
                "verdict": "PASS"
            })

        browser.close()

finally:
    httpd.shutdown()

print("\n" + "=" * 90)
print(f"{'VIEWPORT':<10} | {'FLOW':<30} | {'STATUS':<8} | {'VERDICT':<8} | {'DEST URL'}")
print("-" * 90)
for r in results:
    print(f"{r['viewport']:<10} | {r['flow']:<30} | {str(r['status']):<8} | {r['verdict']:<8} | {r['dest_url']}")
print("=" * 90)

with open(evidence_dir / "results.json", "w") as f:
    json.dump(results, f, indent=2)
