import os
import sys
import time
import subprocess
import socket
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from django.contrib.auth import get_user_model
from django.test.client import Client
from playwright.sync_api import sync_playwright

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()

c = Client()
c.force_login(shadab)
session_key = c.session.session_key

SCREENSHOT_DIR = BASE_DIR / "step67_browser_evidence"
SCREENSHOT_DIR.mkdir(exist_ok=True)

PORT = 8080
server_process = None

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0

if not is_port_in_use(PORT):
    print(f"Starting Django server on 127.0.0.1:{PORT}...")
    server_process = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PORT}", "--noreload"],
        cwd=str(BASE_DIR),
        env=dict(os.environ, LIGHTWEIGHT_DEPLOYMENT="True")
    )
    for _ in range(20):
        time.sleep(1)
        if is_port_in_use(PORT):
            print("Server is listening on port 8080!")
            break
else:
    print(f"Port {PORT} already active, reusing server.")

BASE_URL = f"http://127.0.0.1:{PORT}"

PAGES = [
    ("step67_01_central_hub", f"{BASE_URL}/automation/bank-import/", "Central Integration Hub"),
    ("step67_02_bank_connect_wizard", f"{BASE_URL}/automation/bank-import/connect/", "Independent Bank Connect Wizard"),
    ("step67_03_bank_accounts_list", f"{BASE_URL}/automation/bank-import/accounts/", "Bank Accounts Management"),
    ("step67_04_payment_gateways_hub", f"{BASE_URL}/company/payment-gateways/", "Payment Gateways Hub"),
    ("step67_05_reconciliation_center", f"{BASE_URL}/automation/bank-import/reconcile/", "Automated Reconciliation Center"),
    ("step67_06_brs_report", f"{BASE_URL}/automation/bank-import/brs/", "BRS Statement (Variance Unresolved)"),
    ("step67_07_bank_book", f"{BASE_URL}/reports/bank-book/", "Bank Book General Ledger"),
    ("step67_08_trial_balance", f"{BASE_URL}/reports/erp/trial-balance/", "Statutory ERP Trial Balance"),
]

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
        )
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_cookies([{
            "name": "sessionid",
            "value": session_key,
            "domain": "127.0.0.1",
            "path": "/",
            "httpOnly": True,
            "secure": False,
            "sameSite": "Lax"
        }])

        page = context.new_page()

        for name, url, title in PAGES:
            print(f"\nTesting page: {title} ({url})")
            page.set_viewport_size({"width": 1440, "height": 900})
            resp = page.goto(url, wait_until="networkidle", timeout=15000)
            print(f"  HTTP Status: {resp.status if resp else 'N/A'}")

            # Desktop
            desktop_file = SCREENSHOT_DIR / f"{name}_desktop.png"
            page.screenshot(path=str(desktop_file), full_page=True)
            print(f"  Desktop screenshot saved: {desktop_file.name}")

            # Mobile
            page.set_viewport_size({"width": 375, "height": 667})
            time.sleep(0.5)
            mobile_file = SCREENSHOT_DIR / f"{name}_mobile.png"
            page.screenshot(path=str(mobile_file))
            print(f"  Mobile screenshot saved: {mobile_file.name}")

        browser.close()
finally:
    if server_process:
        print("Stopping server...")
        server_process.terminate()

print("\n" + "="*70)
print("PHASE 9: REAL BROWSER ACCEPTANCE SUITE COMPLETE")
print("="*70)
