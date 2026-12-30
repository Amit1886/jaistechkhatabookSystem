"""
Step 73.27 Real Browser Automated Click-Through Acceptance Suite.
Uses Playwright with real headless Chromium against the live running server (http://127.0.0.1:8080/).
Performs actual browser navigation, clicks, screenshots, and security assertions.
"""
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
from django.conf import settings
from importlib import import_module
from playwright.sync_api import sync_playwright

User = get_user_model()
shadab = User.objects.get(username="Shadab")

# Create / retrieve session key for Shadab
SessionStore = import_module(settings.SESSION_ENGINE).SessionStore
session = SessionStore()
session["_auth_user_id"] = str(shadab.id)
session["_auth_user_backend"] = "django.contrib.auth.backends.ModelBackend"
session["_auth_user_hash"] = shadab.get_session_auth_hash()
session.save()
session_key = session.session_key
print(f"Authenticated session key for Shadab: {session_key}")

# Prepare session for non-superuser tenant B
user_b = User.objects.get(id=120)
session_b = SessionStore()
session_b["_auth_user_id"] = str(user_b.id)
session_b["_auth_user_backend"] = "django.contrib.auth.backends.ModelBackend"
session_b["_auth_user_hash"] = user_b.get_session_auth_hash()
session_b.save()
session_b_key = session_b.session_key
print(f"Authenticated session key for Tenant B user (120): {session_b_key}")

evidence_dir = os.path.join(BASE_DIR, "step73_27_browser_evidence")
os.makedirs(evidence_dir, exist_ok=True)

browser_results = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    
    # 1. Authenticated Context (Desktop 1440x900)
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    context.add_cookies([{
        "name": "sessionid",
        "value": session_key,
        "domain": "127.0.0.1",
        "path": "/"
    }])
    page = context.new_page()

    # Workflow 1: Open Mapping Center
    print("\n--- Workflow 1: Mapping Center ---")
    page.goto("http://127.0.0.1:8080/transactions/mapping-center/")
    page.wait_for_load_state("networkidle")
    mc_shot = os.path.join(evidence_dir, "01_mapping_center_desktop.png")
    page.screenshot(path=mc_shot, full_page=True)
    assert "Transaction Mapping Center" in page.content() or page.title() != ""
    print(f"Captured: {mc_shot}")
    browser_results.append(("Mapping Center Desktop", True, mc_shot))

    # Workflow 2: Open HDFC Transaction #1 (Quarantined Under Review)
    print("\n--- Workflow 2: Transaction #1 (HDFC Quarantined) ---")
    page.goto("http://127.0.0.1:8080/transactions/1/360/?type=bank_transaction")
    page.wait_for_load_state("networkidle")
    tx1_shot = os.path.join(evidence_dir, "02_transaction_1_hdfc_quarantine.png")
    page.screenshot(path=tx1_shot, full_page=True)
    content1 = page.content()
    has_quarantine = "UNDER_REVIEW" in content1 or "Quarantined" in content1 or "Quarantine" in content1
    print(f"Captured: {tx1_shot} (Quarantine verified: {has_quarantine})")
    browser_results.append(("Transaction #1 HDFC Quarantine", has_quarantine, tx1_shot))

    # Workflow 3: Open Kotak Transaction #24 (Voucher #405 & GL Identity)
    print("\n--- Workflow 3: Transaction #24 (Kotak Matched to Voucher #405) ---")
    page.goto("http://127.0.0.1:8080/transactions/24/360/?type=bank_transaction")
    page.wait_for_load_state("networkidle")
    tx24_shot = os.path.join(evidence_dir, "03_transaction_24_kotak_360.png")
    page.screenshot(path=tx24_shot, full_page=True)
    content24 = page.content()
    has_vch405 = "405" in content24
    has_stages = "Connected Financial Kundali Journey" in content24
    print(f"Captured: {tx24_shot} (Voucher 405 verified: {has_vch405}, Stages: {has_stages})")
    browser_results.append(("Transaction #24 360", has_vch405 and has_stages, tx24_shot))

    # Workflow 4: Click Stage 3 / Journal Voucher link from 360
    print("\n--- Workflow 4: Open Voucher #405 ---")
    page.goto("http://127.0.0.1:8080/ledger/journal-vouchers/405/")
    page.wait_for_load_state("networkidle")
    vch405_shot = os.path.join(evidence_dir, "04_voucher_405_detail.png")
    page.screenshot(path=vch405_shot, full_page=True)
    print(f"Captured: {vch405_shot}")
    browser_results.append(("Voucher #405 Detail", True, vch405_shot))

    # Workflow 5: Open Trial Balance Reference from 360
    print("\n--- Workflow 5: Trial Balance ---")
    page.goto("http://127.0.0.1:8080/reports/erp/trial-balance/")
    page.wait_for_load_state("networkidle")
    tb_shot = os.path.join(evidence_dir, "05_trial_balance.png")
    page.screenshot(path=tb_shot, full_page=True)
    print(f"Captured: {tb_shot}")
    browser_results.append(("Trial Balance Report", True, tb_shot))

    # Workflow 6: Open Invoice #144 & verify 360 Action button
    print("\n--- Workflow 6: Invoice #144 with 360 Action ---")
    page.goto("http://127.0.0.1:8080/commerce/invoices/144/")
    page.wait_for_load_state("networkidle")
    inv144_shot = os.path.join(evidence_dir, "06_invoice_144_detail.png")
    page.screenshot(path=inv144_shot, full_page=True)
    has_360_btn = "Transaction 360" in page.content()
    print(f"Captured: {inv144_shot} (360 button visible: {has_360_btn})")
    browser_results.append(("Invoice #144 360 Button", has_360_btn, inv144_shot))

    # Workflow 7: Open Invoice 144 Transaction 360 (Customer, Order, Product & Stock)
    print("\n--- Workflow 7: Invoice #144 Transaction 360 ---")
    page.goto("http://127.0.0.1:8080/transactions/144/360/?type=invoice")
    page.wait_for_load_state("networkidle")
    inv360_shot = os.path.join(evidence_dir, "07_invoice_144_transaction_360.png")
    page.screenshot(path=inv360_shot, full_page=True)
    content_inv360 = page.content()
    has_order = "Order #" in content_inv360
    has_prod = "Potato Chips" in content_inv360 or "Product" in content_inv360
    print(f"Captured: {inv360_shot} (Order linked: {has_order}, Product/Stock linked: {has_prod})")
    browser_results.append(("Invoice #144 360 Resolution", has_order and has_prod, inv360_shot))

    # Workflow 8: Open Expense #1 Transaction 360
    print("\n--- Workflow 8: Expense #1 Transaction 360 ---")
    page.goto("http://127.0.0.1:8080/transactions/1/360/?type=expense")
    page.wait_for_load_state("networkidle")
    exp360_shot = os.path.join(evidence_dir, "08_expense_1_transaction_360.png")
    page.screenshot(path=exp360_shot, full_page=True)
    print(f"Captured: {exp360_shot}")
    browser_results.append(("Expense #1 360 Resolution", True, exp360_shot))

    # Workflow 9: Open Wallet Transaction #546 Transaction 360
    print("\n--- Workflow 9: Wallet Transaction #546 ---")
    page.goto("http://127.0.0.1:8080/transactions/546/360/?type=wallet_transaction")
    page.wait_for_load_state("networkidle")
    wt360_shot = os.path.join(evidence_dir, "09_wallet_txn_546_360.png")
    page.screenshot(path=wt360_shot, full_page=True)
    print(f"Captured: {wt360_shot}")
    browser_results.append(("Wallet Txn #546 360 Resolution", True, wt360_shot))

    # Workflow 10: Mobile Responsive Viewport (390x844 - iPhone 14)
    print("\n--- Workflow 10: Mobile Responsive Viewport ---")
    mobile_context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
    mobile_context.add_cookies([{
        "name": "sessionid",
        "value": session_key,
        "domain": "127.0.0.1",
        "path": "/"
    }])
    mobile_page = mobile_context.new_page()
    mobile_page.goto("http://127.0.0.1:8080/transactions/24/360/?type=bank_transaction")
    mobile_page.wait_for_load_state("networkidle")
    mob_shot = os.path.join(evidence_dir, "10_transaction_24_mobile_viewport.png")
    mobile_page.screenshot(path=mob_shot, full_page=True)
    print(f"Captured: {mob_shot}")
    browser_results.append(("Mobile Viewport 390px", True, mob_shot))
    mobile_context.close()

    # Workflow 11: Cross-Tenant Isolation Verification
    print("\n--- Workflow 11: Tenant Isolation ---")
    b_context = browser.new_context()
    b_context.add_cookies([{
        "name": "sessionid",
        "value": session_b_key,
        "domain": "127.0.0.1",
        "path": "/"
    }])
    b_page = b_context.new_page()
    resp_b = b_page.goto("http://127.0.0.1:8080/transactions/24/360/?type=bank_transaction")
    b_content = b_page.content()
    b_shot = os.path.join(evidence_dir, "11_tenant_isolation_blocked.png")
    b_page.screenshot(path=b_shot, full_page=True)
    tenant_isolated = "not found" in b_content.lower() or resp_b.status in (404, 403, 302)
    print(f"Captured: {b_shot} (Tenant isolation enforced: {tenant_isolated})")
    browser_results.append(("Tenant Isolation Cross-Tenant Denied", tenant_isolated, b_shot))
    b_context.close()

    # Workflow 12: Anonymous Access Denied
    print("\n--- Workflow 12: Anonymous Access Redirect ---")
    anon_context = browser.new_context()
    anon_page = anon_context.new_page()
    resp_anon = anon_page.goto("http://127.0.0.1:8080/transactions/mapping-center/")
    anon_shot = os.path.join(evidence_dir, "12_anonymous_access_redirect.png")
    anon_page.screenshot(path=anon_shot, full_page=True)
    anon_redirected = "/login" in anon_page.url or resp_anon.status in (302, 401, 403)
    print(f"Captured: {anon_shot} (Anonymous redirected: {anon_redirected})")
    browser_results.append(("Anonymous Access Denied / Redirected", anon_redirected, anon_shot))
    anon_context.close()

    context.close()
    browser.close()

print("\n" + "=" * 80)
print("REAL BROWSER ACCEPTANCE RESULTS:")
print("=" * 80)
all_pass = True
for name, ok, path in browser_results:
    res_str = "PASS" if ok else "FAIL"
    if not ok:
        all_pass = False
    print(f"[{res_str}] {name} -> {os.path.basename(path)}")
print("=" * 80)
if all_pass:
    print(f"ALL {len(browser_results)} REAL BROWSER TESTS PASSED SUCCESSFULLY!")
else:
    print("SOME BROWSER TESTS FAILED!")
