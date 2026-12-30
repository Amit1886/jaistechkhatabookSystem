import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import threading
import time
from wsgiref.simple_server import make_server

# Set environment
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from django.core.handlers.wsgi import WSGIHandler

def run_server(httpd):
    httpd.serve_forever()

def main():
    print("Initializing WSGI application...")
    application = WSGIHandler()
    port = 8095
    httpd = make_server("127.0.0.1", port, application)
    
    server_thread = threading.Thread(target=run_server, args=(httpd,), daemon=True)
    server_thread.start()
    print(f"WSGI server running on http://127.0.0.1:{port}/")
    
    time.sleep(1)
    
    output_dir = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\step73_47_browser_evidence"
    os.makedirs(output_dir, exist_ok=True)
    
    from playwright.sync_api import sync_playwright
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        
        # 1. Desktop Context (1440x900)
        desktop_context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = desktop_context.new_page()
        
        # Log in
        print("Logging in on Desktop...")
        page.goto("http://127.0.0.1:8095/accounts/login/")
        page.fill('input[name="identifier"]', "admin")
        page.fill('input[name="password"]', "admin123")
        page.click('button[type="submit"]')
        page.wait_for_timeout(2000)
        
        desktop_targets = [
            ("01_crm_dashboard_desktop.png", "http://127.0.0.1:8095/crm/dashboard/"),
            ("02_bank_book_desktop.png", "http://127.0.0.1:8095/reports/bank-book/"),
            ("03_balance_sheet_desktop.png", "http://127.0.0.1:8095/reports/balance-sheet/"),
            ("04_day_book_desktop.png", "http://127.0.0.1:8095/reports/day-book/"),
            ("05_roj_namcha_desktop.png", "http://127.0.0.1:8095/reports/roj-namcha/"),
            ("06_journal_vouchers_desktop.png", "http://127.0.0.1:8095/ledger/journal-vouchers/"),
            ("07_invoices_desktop.png", "http://127.0.0.1:8095/commerce/invoices/"),
            ("08_orders_desktop.png", "http://127.0.0.1:8095/commerce/orders/"),
            ("09_payments_desktop.png", "http://127.0.0.1:8095/commerce/payments/"),
            ("10_expenses_desktop.png", "http://127.0.0.1:8095/accounts/expenses/"),
            ("11_realtime_health_desktop.png", "http://127.0.0.1:8095/api/v1/realtime/health/?poll=1"),
        ]
        
        print("\n--- DESKTOP (1440x900) ACCEPTANCE NAVIGATION ---")
        for shot_name, url in desktop_targets:
            res = page.goto(url)
            status = res.status if res else 0
            page.wait_for_timeout(1000)
            out_path = os.path.join(output_dir, shot_name)
            page.screenshot(path=out_path, full_page=True)
            print(f"[DESKTOP] {status} {url} -> {shot_name}")
            
        desktop_context.close()
        
        # 2. Mobile Context (390x844)
        mobile_context = browser.new_context(
            viewport={"width": 390, "height": 844},
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Mobile/15E148 Safari/604.1"
        )
        page_mobile = mobile_context.new_page()
        
        # Log in Mobile
        print("\nLogging in on Mobile...")
        page_mobile.goto("http://127.0.0.1:8095/accounts/login/")
        page_mobile.fill('input[name="identifier"]', "admin")
        page_mobile.fill('input[name="password"]', "admin123")
        page_mobile.click('button[type="submit"]')
        page_mobile.wait_for_timeout(2000)
        
        mobile_targets = [
            ("12_bank_book_mobile.png", "http://127.0.0.1:8095/reports/bank-book/"),
            ("13_balance_sheet_mobile.png", "http://127.0.0.1:8095/reports/balance-sheet/"),
            ("14_day_book_mobile.png", "http://127.0.0.1:8095/reports/day-book/"),
            ("15_invoices_mobile.png", "http://127.0.0.1:8095/commerce/invoices/"),
            ("16_expenses_mobile.png", "http://127.0.0.1:8095/accounts/expenses/"),
        ]
        
        print("\n--- MOBILE (390x844) ACCEPTANCE NAVIGATION ---")
        for shot_name, url in mobile_targets:
            res = page_mobile.goto(url)
            status = res.status if res else 0
            page_mobile.wait_for_timeout(1000)
            out_path = os.path.join(output_dir, shot_name)
            page_mobile.screenshot(path=out_path, full_page=True)
            print(f"[MOBILE] {status} {url} -> {shot_name}")
            
        mobile_context.close()
        browser.close()
        
    print("\nAll browser acceptance audits completed successfully!")
    httpd.shutdown()
    return 0

if __name__ == "__main__":
    sys.exit(main())
