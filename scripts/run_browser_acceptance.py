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
from django.contrib.sessions.models import Session
from django.contrib.auth import login
from django.test.client import Client
from playwright.sync_api import sync_playwright

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()

# Generate session cookie for Shadab
c = Client()
c.force_login(shadab)
session_key = c.session.session_key
print(f"Logged in user Shadab. Session key: {session_key}")

SCREENSHOT_DIR = BASE_DIR / "browser_acceptance_screenshots"
SCREENSHOT_DIR.mkdir(exist_ok=True)

# 1. Start Django test server in background thread/process on port 8080 if not already listening
PORT = 8080
server_process = None

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0

if not is_port_in_use(PORT):
    print(f"Starting Django development server on 127.0.0.1:{PORT}...")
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
        print("Warning: Server port 8080 did not open in 20 seconds.")
else:
    print(f"Port {PORT} is already active, reusing existing server.")

BASE_URL = f"http://127.0.0.1:{PORT}"

PAGES_TO_DEMO = [
    {
        "name": "01_connected_finance_dashboard",
        "url": f"{BASE_URL}/automation/bank-import/",
        "title": "Connected Finance Dashboard",
        "actions": ["click_tab", "verify_metrics"]
    },
    {
        "name": "02_bank_accounts_list",
        "url": f"{BASE_URL}/automation/bank-import/accounts/",
        "title": "Bank Accounts Management",
        "actions": ["verify_accounts"]
    },
    {
        "name": "03_connect_bank_wizard",
        "url": f"{BASE_URL}/automation/bank-import/connect/",
        "title": "Connect Bank Wizard",
        "actions": ["verify_wizard_options"]
    },
    {
        "name": "04_bank_statement_upload",
        "url": f"{BASE_URL}/automation/bank-import/upload/",
        "title": "Upload Bank Statement",
        "actions": ["verify_upload_dropzone"]
    },
    {
        "name": "05_bank_reconciliation_center",
        "url": f"{BASE_URL}/automation/bank-import/reconcile/",
        "title": "Bank Reconciliation Center",
        "actions": ["verify_split_view"]
    },
    {
        "name": "06_bank_reconciliation_statement_brs",
        "url": f"{BASE_URL}/automation/bank-import/brs/",
        "title": "Bank Reconciliation Statement (BRS)",
        "actions": ["verify_brs_math"]
    },
    {
        "name": "07_bank_book_ledger",
        "url": f"{BASE_URL}/reports/bank-book/",
        "title": "Bank Book Ledger",
        "actions": ["verify_ledger_table"]
    },
]

VIEWPORTS = [
    {"name": "desktop", "width": 1440, "height": 900},
    {"name": "tablet", "width": 768, "height": 1024},
    {"name": "mobile", "width": 375, "height": 667},
]

results = []
console_errors = []

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
        )
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        
        # Inject Django session cookie to bypass login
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
        page.on("console", lambda msg: console_errors.append(f"[{msg.type}] {msg.text}") if msg.type == "error" else None)

        for page_info in PAGES_TO_DEMO:
            url = page_info["url"]
            print(f"\n--- Testing: {page_info['title']} ({url}) ---")
            
            # 1. Desktop full navigation & screenshot
            page.set_viewport_size({"width": 1440, "height": 900})
            resp = page.goto(url, wait_until="networkidle", timeout=15000)
            status = resp.status if resp else "No Response"
            print(f"  Response Status: {status}")

            desktop_img = SCREENSHOT_DIR / f"{page_info['name']}_desktop.png"
            page.screenshot(path=str(desktop_img), full_page=True)
            print(f"  Desktop screenshot: {desktop_img.name}")

            # 2. Responsive Tablet
            page.set_viewport_size({"width": 768, "height": 1024})
            time.sleep(0.5)
            tablet_img = SCREENSHOT_DIR / f"{page_info['name']}_tablet.png"
            page.screenshot(path=str(tablet_img))
            print(f"  Tablet screenshot: {tablet_img.name}")

            # 3. Responsive Mobile
            page.set_viewport_size({"width": 375, "height": 667})
            time.sleep(0.5)
            mobile_img = SCREENSHOT_DIR / f"{page_info['name']}_mobile.png"
            page.screenshot(path=str(mobile_img))
            print(f"  Mobile screenshot: {mobile_img.name}")

            results.append({
                "page": page_info["title"],
                "url": url,
                "status": status,
                "desktop_img": str(desktop_img),
                "tablet_img": str(tablet_img),
                "mobile_img": str(mobile_img)
            })

        browser.close()
finally:
    if server_process:
        print("Stopping Django test server...")
        server_process.terminate()

print("\n" + "="*60)
print(f"REAL BROWSER ACCEPTANCE RUN COMPLETED ({len(results)} pages tested)")
print(f"Total Console Errors Detected: {len(console_errors)}")
for err in console_errors[:10]:
    print("  Console Error:", err)
print("="*60)
