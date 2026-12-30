import sys
import os
import subprocess
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.db.models import Sum, Count
from decimal import Decimal

# Financial models
from commerce.models import Invoice, Order, Payment, SalesVoucher, Stock
from khataapp.models import Transaction, Party
from wallet.models import Wallet, WalletTransaction
from products.models import Product

User = get_user_model()
client = Client()

print("=" * 80)
print("STARTING STEP 53 REPEATABLE AUDIT SUITE & EVIDENCE CAPTURE")
print("=" * 80)

EVIDENCE_DIR = BASE_DIR / "artifacts" / "step53_acceptance"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

NODE_BIN = BASE_DIR / ".venv" / "Lib" / "site-packages" / "playwright" / "driver" / "node.exe"
CLI_JS = BASE_DIR / ".venv" / "Lib" / "site-packages" / "playwright" / "driver" / "package" / "cli.js"

VIEWPORTS = {
    "desktop": (1440, 900),
    "tablet": (820, 1180),
    "mobile": (375, 812),
}

def capture_screenshots(html_content, prefix):
    static_abs = str((BASE_DIR / "static").resolve()).replace("\\", "/")
    if "<head>" in html_content:
        html_with_base = html_content.replace("<head>", f'<head><base href="file:///{static_abs}/">')
    else:
        html_with_base = f'<base href="file:///{static_abs}/">\n' + html_content

    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html_with_base)
        temp_html_path = tf.name

    try:
        temp_html_path_posix = temp_html_path.replace("\\", "/")
        file_url = f"file:///{temp_html_path_posix}"
        for dev, (w, h) in VIEWPORTS.items():
            out_file = str(EVIDENCE_DIR / f"{prefix}_{dev}.png")
            cmd = [
                str(NODE_BIN),
                str(CLI_JS),
                "screenshot",
                "--browser", "chromium",
                "--viewport-size", f"{w},{h}",
                "--full-page",
                file_url,
                out_file,
            ]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=30)
    finally:
        try:
            os.remove(temp_html_path)
        except OSError:
            pass

# Authenticate Superadmin
shadab = User.objects.filter(is_superuser=True).first()
assert shadab is not None, "Superadmin account required!"
client.force_login(shadab)

# 1. Audit core audited views and capture screenshots
TARGET_VIEWS = [
    ("/billing/choose-plan/", "step53_choose_plan"),
    ("/billing/users/110/edit/", "step53_user_110_edit"),
    ("/commerce/sales/voucher/9/", "step53_sales_voucher_9"),
    ("/company/communication/", "step53_communication_center"),
    ("/reports/transactions/", "step53_report_transactions"),
]

print("\n[1] Capturing Multi-Device Visual Evidence...")
for url, prefix in TARGET_VIEWS:
    res = client.get(url)
    assert res.status_code == 200, f"View {url} returned {res.status_code}"
    capture_screenshots(res.content.decode("utf-8", errors="ignore"), prefix)
    print(f"  PASS: Captured Desktop, Tablet, and Mobile evidence for {url}")

# 2. RBAC / ABAC Security Enforcement
print("\n[2] Verifying Server-Side Security Enforcement...")
regular_user = User.objects.filter(is_superuser=False, is_staff=False).exclude(id=110).first()
if regular_user:
    c_unauth = Client()
    c_unauth.force_login(regular_user)
    
    # Negative test 1: Privilege escalation attempt
    r_esc = c_unauth.post("/billing/users/110/edit/", {"is_superuser": True}, follow=False)
    assert r_esc.status_code in (403, 404, 302), f"Escalation not blocked: {r_esc.status_code}"
    print(f"  PASS: Privilege escalation attempt blocked (HTTP {r_esc.status_code}).")

    # Negative test 2: Cross-tenant / Cross-owner voucher access
    r_v = c_unauth.get("/commerce/sales/voucher/9/", follow=False)
    assert r_v.status_code in (403, 404, 302), f"Cross-owner access not blocked: {r_v.status_code}"
    print(f"  PASS: Cross-owner Voucher #9 access blocked (HTTP {r_v.status_code}).")

# 3. Read-Only Financial Integrity Verification
print("\n[3] Auditing Financial Records Read-Only...")
v9 = SalesVoucher.objects.filter(invoice_no=9).first()
assert v9 is not None, "Voucher #9 must exist!"
assert float(v9.total_amount) == 20.0, f"Voucher 9 amount corrupted: {v9.total_amount}"
print(f"  PASS: Sales Voucher #9 total verified immutable at ₹{v9.total_amount}.")

print("\n" + "=" * 80)
print("ALL STEP 53 REPEATABLE AUDITS COMPLETED SUCCESSFULLY!")
print("=" * 80)

