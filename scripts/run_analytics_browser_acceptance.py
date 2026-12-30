import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
shadab = User.objects.get(username="Shadab")

def make_session_cookie(user):
    session = SessionStore()
    session[django.contrib.auth.SESSION_KEY] = str(user.pk)
    session[django.contrib.auth.BACKEND_SESSION_KEY] = 'django.contrib.auth.backends.ModelBackend'
    session[django.contrib.auth.HASH_SESSION_KEY] = user.get_session_auth_hash()
    session.save()
    return session.session_key

shadab_cookie = make_session_cookie(shadab)
BASE_URL = "http://127.0.0.1:8080"
ARTIFACT_DIR = r"C:\Users\hp\.gemini\antigravity\brain\a59a9ea5-9fac-4246-ba83-8d28d5111124"

pages_to_verify = [
    ("dashboard", f"{BASE_URL}/analytics/dashboard/?preset=this_year", "01_analytics_executive_dashboard.png"),
    ("sales", f"{BASE_URL}/analytics/sales/?preset=this_year", "02_analytics_sales_drilldown.png"),
    ("inventory", f"{BASE_URL}/analytics/inventory/?preset=this_year", "03_analytics_inventory_wac.png"),
    ("profitability", f"{BASE_URL}/analytics/profitability/?preset=this_year", "04_analytics_product_profitability.png"),
    ("pnl", f"{BASE_URL}/analytics/profit-loss/?preset=this_year", "05_analytics_profit_and_loss.png"),
    ("cash_flow", f"{BASE_URL}/analytics/cash-flow/?preset=this_year", "06_analytics_cash_flow.png"),
    ("stock_alerts", f"{BASE_URL}/analytics/stock-alerts/?preset=this_year", "07_analytics_stock_alerts.png"),
    ("business_advisor", f"{BASE_URL}/analytics/business-advisor/?preset=this_year", "08_analytics_business_advisor.png"),
]

def run():
    print("=" * 80)
    print("STARTING BUSINESS ANALYTICS PLAYWRIGHT BROWSER ACCEPTANCE")
    print("=" * 80)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_cookies([{
            "name": "sessionid",
            "value": shadab_cookie,
            "domain": "127.0.0.1",
            "path": "/"
        }])
        page = context.new_page()

        for label, url, img_name in pages_to_verify:
            print(f"Loading {label}: {url}")
            page.goto(url, wait_until="networkidle", timeout=15000)
            page.wait_for_timeout(1000)
            out_path = os.path.join(ARTIFACT_DIR, img_name)
            page.screenshot(path=out_path, full_page=True)
            print(f"  [SAVED] {img_name}")

        browser.close()
        print("ALL 8 BUSINESS ANALYTICS PAGES CAPTURED SUCCESSFULLY!")

if __name__ == "__main__":
    run()
