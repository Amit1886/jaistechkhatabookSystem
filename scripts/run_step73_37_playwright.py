import os
import sys
import time

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.db import SessionStore
from playwright.sync_api import sync_playwright

User = get_user_model()
admin = User.objects.get(username="admin")

def make_session_cookie(user):
    session = SessionStore()
    session[django.contrib.auth.SESSION_KEY] = str(user.pk)
    session[django.contrib.auth.BACKEND_SESSION_KEY] = 'django.contrib.auth.backends.ModelBackend'
    session[django.contrib.auth.HASH_SESSION_KEY] = user.get_session_auth_hash()
    session.save()
    return session.session_key

admin_cookie = make_session_cookie(admin)
BASE_URL = "http://127.0.0.1:8080"
EVIDENCE_DIR = os.path.join(BASE_DIR, "step73_37_browser_evidence")
os.makedirs(EVIDENCE_DIR, exist_ok=True)


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1400, "height": 900})
        context.add_cookies([{
            "name": "sessionid",
            "value": admin_cookie,
            "domain": "127.0.0.1",
            "path": "/",
            "httpOnly": True,
            "secure": False,
        }])
        page = context.new_page()

        print("1. Opening Consolidated Bank Transactions Feed...")
        page.goto(f"{BASE_URL}/automation/bank-import/transactions/")
        page.wait_for_load_state("networkidle")
        time.sleep(1)
        page.screenshot(path=os.path.join(EVIDENCE_DIR, "01_consolidated_transactions_interactive_feed.png"))

        print("2. Clicking CREDIT button to trigger Source Explanation Drawer...")
        credit_btn = page.locator(".clickable-source-btn").first
        if credit_btn.is_visible():
            credit_btn.click()
            time.sleep(2)
            page.screenshot(path=os.path.join(EVIDENCE_DIR, "02_credit_source_explanation_drawer.png"))

            # Close drawer
            close_btn = page.locator("#universalSourceDrawer .btn-close")
            if close_btn.is_visible():
                close_btn.click()
                time.sleep(0.5)

        print("3. Filtering to IDFC Account #6 and clicking PARSER DEFECT button...")
        page.goto(f"{BASE_URL}/automation/bank-import/transactions/?account_id=6")
        page.wait_for_load_state("networkidle")
        time.sleep(1)
        parser_btn = page.locator(".clickable-source-btn:has-text('PARSER DEFECT')").first
        if parser_btn.is_visible():
            parser_btn.click()
            time.sleep(2)
            page.screenshot(path=os.path.join(EVIDENCE_DIR, "03_idfc_parser_defect_drawer_audit.png"))

            close_btn = page.locator("#universalSourceDrawer .btn-close")
            if close_btn.is_visible():
                close_btn.click()
                time.sleep(0.5)

        print("4. Opening Full Transaction 360 Kundali for Bank Transaction #1...")
        page.goto(f"{BASE_URL}/transactions/1/360/?type=bank_transaction")
        page.wait_for_load_state("networkidle")
        time.sleep(1)
        page.screenshot(path=os.path.join(EVIDENCE_DIR, "04_transaction_360_kundali_journey.png"))

        print("5. Navigating to Bank Book with clickable entries...")
        page.goto(f"{BASE_URL}/reports/bank-book/?account_id=5")
        page.wait_for_load_state("networkidle")
        time.sleep(1)
        page.screenshot(path=os.path.join(EVIDENCE_DIR, "05_bank_book_clickable_cells.png"))

        print("6. Navigating to Journal Vouchers with interactive 360 badges...")
        page.goto(f"{BASE_URL}/ledger/journal-vouchers/")
        page.wait_for_load_state("networkidle")
        time.sleep(1)
        page.screenshot(path=os.path.join(EVIDENCE_DIR, "06_journal_vouchers_clickable_list.png"))

        print("7. Testing Mobile Viewport (iPhone 14)...")
        mobile_context = browser.new_context(viewport={"width": 390, "height": 844})
        mobile_context.add_cookies([{
            "name": "sessionid",
            "value": admin_cookie,
            "domain": "127.0.0.1",
            "path": "/",
            "httpOnly": True,
            "secure": False,
        }])
        mobile_page = mobile_context.new_page()
        mobile_page.goto(f"{BASE_URL}/automation/bank-import/transactions/")
        mobile_page.wait_for_load_state("networkidle")
        time.sleep(1)
        mobile_page.screenshot(path=os.path.join(EVIDENCE_DIR, "07_mobile_clickable_transactions.png"))

        browser.close()
        print("Playwright browser visual validation completed successfully!")


if __name__ == "__main__":
    run()
