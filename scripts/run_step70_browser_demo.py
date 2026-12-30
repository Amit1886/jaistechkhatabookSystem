import os
import sys
import time
import socket
import subprocess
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

SCREENSHOT_DIR = BASE_DIR / "step70_browser_evidence"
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
    for _ in range(25):
        time.sleep(1)
        if is_port_in_use(PORT):
            print("Server is listening on port 8080!")
            break
else:
    print(f"Port {PORT} already active, reusing server.")

BASE_URL = f"http://127.0.0.1:{PORT}"

PAGES = [
    ("step70_01_recon_dashboard", f"{BASE_URL}/automation/bank-import/", "Automated Reconciliation Dashboard"),
    ("step70_02_bank_workspace", f"{BASE_URL}/automation/bank-import/reconcile/", "Bank Reconciliation Workspace"),
    ("step70_03_gateway_reconciliation", f"{BASE_URL}/automation/bank-import/gateway-reconciliation/", "Payment Gateway Reconciliation"),
    ("step70_04_proposed_adjustments", f"{BASE_URL}/automation/bank-import/proposed-adjustments/", "Proposed Accounting Adjustments"),
    ("step70_05_exceptions_center", f"{BASE_URL}/reports/scheduled-reconciliation/exceptions/", "Exception Management Center"),
    ("step70_06_approvals_center", f"{BASE_URL}/reports/scheduled-reconciliation/approvals/", "Approval History & Authorization"),
    ("step70_07_brs_report", f"{BASE_URL}/automation/bank-import/brs/", "BRS Report & History"),
    ("step70_08_reconciliation_settings", f"{BASE_URL}/reports/scheduled-reconciliation/admin-policy/", "Reconciliation Policy Settings"),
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
            print(f"\nTesting: {title} ({url})")
            page.set_viewport_size({"width": 1440, "height": 900})
            resp = page.goto(url, wait_until="networkidle", timeout=15000)
            print(f"  HTTP Status: {resp.status if resp else 'N/A'}")

            # Desktop Screenshot
            desktop_file = SCREENSHOT_DIR / f"{name}_desktop.png"
            page.screenshot(path=str(desktop_file), full_page=True)
            print(f"  Desktop screenshot: {desktop_file.name}")

            # Mobile Screenshot
            page.set_viewport_size({"width": 375, "height": 667})
            page.goto(url, wait_until="networkidle", timeout=15000)
            mobile_file = SCREENSHOT_DIR / f"{name}_mobile.png"
            page.screenshot(path=str(mobile_file), full_page=True)
            print(f"  Mobile screenshot: {mobile_file.name}")

        browser.close()
        print("\nAll 16 browser screenshots captured successfully!")

finally:
    if server_process:
        print("Terminating spawned Django server...")
        server_process.terminate()

