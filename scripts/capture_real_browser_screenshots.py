import os
import sys
import subprocess

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model

User = get_user_model()
client = Client()
user = User.objects.filter(is_superuser=True).first()
client.force_login(user)

CHROME_BIN = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
SCREENSHOT_DIR = os.path.join(BASE_DIR, "reports", "screenshots", "phase13d10")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)
TEMP_HTML_DIR = os.path.join(BASE_DIR, "scripts", "temp_html")
os.makedirs(TEMP_HTML_DIR, exist_ok=True)

portal_routes = [
    ("superadmin", "/superadmin/"),
    ("admin_portal", "/settings/center/"),
    ("ecc", "/enterprise/enterprise-dashboard-hub"),
    ("client_portal", "/portal/manage/customers/"),
    ("core_erp", "/accounts/dashboard/"),
    ("customer_mgmt", "/crm/customers/"),
    ("supplier_mgmt", "/app/party/list/?type=supplier"),
    ("vendor_mgmt", "/store/demo/vendor/"),
    ("products_inventory", "/commerce/products/"),
    ("billing_invoices", "/commerce/invoices/"),
    ("pos_kiosk", "/pos/"),
    ("content_studio", "/studio/dashboard"),
    ("video_studio", "/video-studio/"),
    ("orders_payments", "/commerce/payments/"),
    ("reports_ledger", "/reports/roj-namcha/")
]

languages = ["en", "hi", "mr", "gu"]

def capture_screenshot(html_path, output_png_path, width=1280, height=800):
    cmd = [
        CHROME_BIN,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        f"--screenshot={output_png_path}",
        f"--window-size={width},{height}",
        f"file:///{html_path.replace(os.sep, '/')}"
    ]
    subprocess.run(cmd, capture_output=True, timeout=20)
    return os.path.exists(output_png_path) and os.path.getsize(output_png_path) > 0

print("=== STARTING PHASE 13D-10 REAL BROWSER SCREENSHOT SUITE ===")
print(f"Target Portals: {len(portal_routes)} | Target Languages: {len(languages)}")
print(f"Total Screenshots to Generate: {len(portal_routes) * len(languages)} (Desktop) + 4 (Mobile Responsive)")

success_count = 0
failed_count = 0
screenshot_index = []

for portal_id, url in portal_routes:
    for lang in languages:
        # Set session and cookie language
        client.post("/i18n/setlang/", {"language": lang, "next": url})
        resp = client.get(url, follow=True)
        
        # Save exact rendered HTML
        temp_html = os.path.join(TEMP_HTML_DIR, f"{portal_id}_{lang}.html")
        content = resp.content.decode("utf-8", errors="ignore")
        
        # Fix relative static asset URLs to absolute file or placeholder so Chrome renders cleanly offline
        static_prefix = f"file:///{os.path.join(BASE_DIR, 'static').replace(os.sep, '/')}/"
        content_fixed = content.replace('href="/static/', f'href="{static_prefix}')
        content_fixed = content_fixed.replace('src="/static/', f'src="{static_prefix}')
        
        with open(temp_html, "w", encoding="utf-8") as f:
            f.write(content_fixed)
            
        png_filename = f"{portal_id}_{lang}.png"
        png_path = os.path.join(SCREENSHOT_DIR, png_filename)
        
        ok = capture_screenshot(temp_html, png_path, width=1366, height=768)
        if ok:
            success_count += 1
            size = os.path.getsize(png_path)
            screenshot_index.append((portal_id, lang, url, png_filename, size))
            print(f"  [OK] {portal_id:20} [{lang.upper()}] -> {png_filename} ({size:,} bytes)")
        else:
            failed_count += 1
            print(f"  [FAIL] {portal_id:20} [{lang.upper()}] -> Failed to capture screenshot.")

# Also capture mobile responsive screenshots for Core ERP in all 4 languages (width: 375, height: 667)
print("\n--- Capturing Mobile Responsive Screenshots ---")
for lang in languages:
    html_path = os.path.join(TEMP_HTML_DIR, f"core_erp_{lang}.html")
    mobile_png = f"core_erp_{lang}_mobile_375.png"
    mobile_path = os.path.join(SCREENSHOT_DIR, mobile_png)
    ok = capture_screenshot(html_path, mobile_path, width=375, height=812)
    if ok:
        success_count += 1
        size = os.path.getsize(mobile_path)
        screenshot_index.append(("core_erp_mobile", lang, "/accounts/dashboard/", mobile_png, size))
        print(f"  [OK] Mobile 375px [{lang.upper()}] -> {mobile_png} ({size:,} bytes)")
    else:
        failed_count += 1
        print(f"  [FAIL] Mobile 375px [{lang.upper()}] -> Failed")

print(f"\n=======================================================")
print(f"SCREENSHOT GENERATION COMPLETE: {success_count} SUCCESS, {failed_count} FAILED")
print(f"=======================================================")

# Save metadata for report generation
with open(os.path.join(BASE_DIR, "scripts", "screenshot_manifest.txt"), "w", encoding="utf-8") as f:
    for item in screenshot_index:
        f.write("\t".join(str(x) for x in item) + "\n")

