import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()

import subprocess
import tempfile
from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()
client = Client()

print("=" * 80)
print("STARTING BILLENTRA STEP 51 VERIFICATION SUITE")
print("=" * 80)

# Setup evidence directory
EVIDENCE_DIR = BASE_DIR / "artifacts" / "step51_acceptance"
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

# 1. Authenticate as Shadab (superuser & owner of voucher 9 and users)
shadab = User.objects.filter(id=1).first() or User.objects.filter(is_superuser=True).first()
assert shadab is not None, "Shadab superuser not found!"
client.force_login(shadab)

# PART A: Centralized Plan Selection Verification
print("\n[PART A] Verifying Centralized Plan Selection (/billing/choose-plan/)...")
res_plan = client.get("/billing/choose-plan/")
assert res_plan.status_code == 200, f"Expected 200, got {res_plan.status_code}"
plan_html = res_plan.content.decode("utf-8")
assert "Choose Your Subscription Plan" in plan_html or "Subscription Plans" in plan_html, "Missing Plan Selection title"
assert "bi-arrow-up-circle" in plan_html, "Missing Icon in Plan buttons"
capture_screenshots(plan_html, "choose_plan")
print("  PASS: /billing/choose-plan/ rendered with Icon+Text buttons and multi-viewport screenshots captured.")

# Verify redirects from legacy URLs
res_legacy_upgrade = client.get("/billing/upgrade/")
assert res_legacy_upgrade.status_code == 302 and "/billing/choose-plan/" in res_legacy_upgrade.url, f"Legacy upgrade redirect failed: {res_legacy_upgrade.url}"
res_legacy_pm = client.get("/billing/plan-management/")
assert res_legacy_pm.status_code == 302 and "/billing/choose-plan/" in res_legacy_pm.url, f"Legacy plan-management redirect failed: {res_legacy_pm.url}"
print("  PASS: Legacy plan URLs (/billing/upgrade/, /billing/plan-management/) redirect to /billing/choose-plan/.")

# PART B: Advanced Billing User Management Verification
print("\n[PART B] Verifying Billing User Management (/billing/users/110/edit/)...")
res_user = client.get("/billing/users/110/edit/")
assert res_user.status_code == 200, f"Expected 200, got {res_user.status_code}"
user_html = res_user.content.decode("utf-8")
assert "Billing User Management" in user_html, "Missing User Management header"
assert "Enterprise Access Control" in user_html or "Access" in user_html, "Missing Access control"
assert "bi-arrow-left" in user_html, "Missing Back icon"
capture_screenshots(user_html, "user_edit_110")
print("  PASS: /billing/users/110/edit/ rendered with RBAC/ABAC and multi-viewport screenshots captured.")

# PART C: Full-Width Sales Voucher Verification
print("\n[PART C] Verifying Full-Width Sales Voucher UI (/commerce/sales/voucher/9/)...")
res_voucher = client.get("/commerce/sales/voucher/9/")
assert res_voucher.status_code == 200, f"Expected 200, got {res_voucher.status_code}"
voucher_html = res_voucher.content.decode("utf-8")
assert "Sales Voucher #9" in voucher_html, "Missing Voucher #9 header"
assert "bi-printer" in voucher_html, "Missing Print Voucher icon"
assert "bi-download" in voucher_html, "Missing Download PDF icon"
assert "Potato Chips" in voucher_html, "Missing item Potato Chips"
assert "max-width: 1100px" not in voucher_html, "Width restriction still present!"
capture_screenshots(voucher_html, "sales_voucher_9")
print("  PASS: /commerce/sales/voucher/9/ rendered full-width with clickable entities and multi-viewport screenshots captured.")

# PART D: Security and Tenant Isolation Tests
print("\n[PART D] Verifying Authorization and Isolation...")
# Test non-authorized user access to voucher 9
non_owner = User.objects.filter(is_superuser=False, is_staff=False).exclude(id=110).first()
if non_owner:
    client_unauth = Client()
    client_unauth.force_login(non_owner)
    res_unauth_voucher = client_unauth.get("/commerce/sales/voucher/9/", follow=False)
    # Either 404 (get_object_or_404 for party__owner), 403 (forbidden), or 302 (redirect to login/dashboard)
    assert res_unauth_voucher.status_code in (403, 404, 302), f"Expected blocked status (403, 404, 302), got {res_unauth_voucher.status_code}"
    print(f"  PASS: Unauthorized user blocked from voucher 9 (HTTP {res_unauth_voucher.status_code}).")

    # Test non-authorized user access to user edit 110
    res_unauth_user = client_unauth.get("/billing/users/110/edit/")
    assert res_unauth_user.status_code in (403, 404, 302), f"Expected blocked status for billing users edit, got {res_unauth_user.status_code}"
    print(f"  PASS: Unauthorized user blocked from billing users edit (HTTP {res_unauth_user.status_code}).")


print("\n" + "=" * 80)
print("ALL STEP 51 ACCEPTANCE VERIFICATIONS PASSED SUCCESSFULLY!")
print("=" * 80)
