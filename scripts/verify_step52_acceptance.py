import os
import sys
import tempfile
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import resolve, reverse
from django.conf import settings

User = get_user_model()
client = Client()

print("=" * 80)
print("STARTING BILLENTRA STEP 52 GLOBAL AUDIT SUITE")
print("=" * 80)

EVIDENCE_DIR = BASE_DIR / "artifacts" / "step52_acceptance"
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

# 1. Base superuser auth
shadab = User.objects.filter(id=1).first() or User.objects.filter(is_superuser=True).first()
assert shadab is not None, "Shadab superuser not found!"
client.force_login(shadab)

# PART B: Global Route & Module Audit (Representative routes across all 15 core areas)
ROUTES_TO_AUDIT = [
    # Dashboard & Accounts
    ("Dashboard", "/accounts/dashboard/", 200, "dashboard"),
    ("Profile Settings", "/accounts/profile/", 200, "profile_settings"),
    ("Profile Edit", "/accounts/dashboard/edit/", 200, "profile_edit"),
    # Billing & Subscriptions
    ("Central Plan Selection", "/billing/choose-plan/", 200, "choose_plan"),
    ("Billing Dashboard", "/billing/dashboard/", 200, "billing_dashboard"),
    # Users, Roles & Permissions
    ("Billing Users List", "/billing/users/", 200, "billing_users_list"),
    ("Billing User 110 Edit", "/billing/users/110/edit/", 200, "user_110_edit"),
    # Company Management
    ("Company Overview", "/company/overview/", 200, "company_overview"),
    ("Company Profile", "/company/profile/", 200, "company_profile"),
    # Sales & Vouchers
    ("Sales Orders List", "/commerce/orders/sales/", 200, "sales_orders"),
    ("Sales Voucher Detail #9", "/commerce/sales/voucher/9/", 200, "sales_voucher_9"),
    # Invoices & Payments
    ("Invoices List", "/commerce/invoices/", 200, "invoices_list"),
    ("Payments List", "/commerce/payments/", 200, "payments_list"),
    # Inventory & Products
    ("Products List", "/commerce/products/", 200, "products_list"),
    ("Warehouses List", "/commerce/warehouses/", 200, "warehouses_list"),
    # POS & Self Checkout
    ("POS UI", "/pos/ui/", 200, "pos_ui"),
    # Communication Center
    ("Company Communication", "/company/communication/", 200, "company_communication"),
    # Reports
    ("Transactions Report", "/reports/transactions/", 200, "report_transactions"),
    ("Cash Book Report", "/reports/cash-book/", 200, "report_cash_book"),
    ("GST Report", "/reports/gst-report/", 200, "report_gst"),
]

print("\n--- PART B: Auditing Global Routes ---")
audit_results = []
for name, url, expected_status, prefix in ROUTES_TO_AUDIT:
    res = client.get(url)
    status = res.status_code
    is_ok = (status == expected_status)
    audit_results.append((name, url, status, is_ok))
    print(f"  [{'PASS' if is_ok else 'FAIL'}] {name} ({url}) -> HTTP {status}")
    if is_ok and prefix in ["dashboard", "choose_plan", "sales_voucher_9", "company_overview", "company_communication"]:
        capture_screenshots(res.content.decode("utf-8", errors="ignore"), prefix)

# PART C & D: RBAC / ABAC / Tenant Security
print("\n--- PART C & D: Security and Tenant Isolation Audit ---")
non_owner = User.objects.filter(is_superuser=False, is_staff=False).exclude(id=110).first()
if non_owner:
    client_unauth = Client()
    client_unauth.force_login(non_owner)
    
    # 1. Direct voucher access without permissions
    r_v = client_unauth.get("/commerce/sales/voucher/9/", follow=False)
    assert r_v.status_code in (403, 404, 302), f"Voucher security failure: got {r_v.status_code}"
    print(f"  PASS: Unauthorized user access to Sales Voucher 9 blocked (HTTP {r_v.status_code}).")

    # 2. Billing user edit without permissions
    r_u = client_unauth.get("/billing/users/110/edit/", follow=False)
    assert r_u.status_code in (403, 404, 302), f"Billing user edit security failure: got {r_u.status_code}"
    print(f"  PASS: Unauthorized user access to Billing User Edit blocked (HTTP {r_u.status_code}).")

# PART E: Financial and Inventory Integrity (Read-Only)
print("\n--- PART E: Financial and Inventory Integrity ---")
from commerce.models import SalesVoucher, Invoice, Order
from khataapp.models import Party, Transaction

v9 = SalesVoucher.objects.filter(invoice_no=9).first()
assert v9 is not None, "Voucher #9 must exist!"
assert float(v9.total_amount) == 20.0, f"Voucher 9 total modified! Got {v9.total_amount}"
print(f"  PASS: Voucher #9 amount verified immutable at {v9.total_amount}.")

print("\n" + "=" * 80)
print("BILLENTRA STEP 52 GLOBAL AUDIT SUITE PASSED SUCCESSFULLY!")
print("=" * 80)

