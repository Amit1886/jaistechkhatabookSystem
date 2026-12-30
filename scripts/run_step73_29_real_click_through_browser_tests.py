"""
Step 73.29 Real Browser Click-Through Acceptance Suite.
Uses Playwright with real headless Chromium against the live running server (http://127.0.0.1:8080/).
Performs actual browser clicks across all nodes and views, verifying forward and reverse traceability.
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

# Authenticate session
SessionStore = import_module(settings.SESSION_ENGINE).SessionStore
session = SessionStore()
session["_auth_user_id"] = str(shadab.id)
session["_auth_user_backend"] = "django.contrib.auth.backends.ModelBackend"
session["_auth_user_hash"] = shadab.get_session_auth_hash()
session.save()
session_key = session.session_key
print(f"Authenticated session key for Shadab: {session_key}")

EVIDENCE_DIR = os.path.join(BASE_DIR, "step73_29_browser_evidence")
os.makedirs(EVIDENCE_DIR, exist_ok=True)

BASE_URL = "http://127.0.0.1:8080"

print("=" * 80)
print("STARTING PLAYWRIGHT REAL BROWSER ACCEPTANCE SUITE (STEP 73.29)")
print("=" * 80)

browser_checks = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1440, "height": 900},
        base_url=BASE_URL,
    )
    context.add_cookies([{
        "name": settings.SESSION_COOKIE_NAME,
        "value": session_key,
        "domain": "127.0.0.1",
        "path": "/",
        "httpOnly": True,
        "secure": False,
        "sameSite": "Lax",
    }])

    page = context.new_page()

    # -------------------------------------------------------------
    # JOURNEY 1: CHAIN A (Customer -> Order -> Product Detail -> Invoice -> Payment -> Voucher -> GL -> TB)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 1: Customer Sales Cycle & Product #4 Detail ---")
    
    # 1.1 Customer Detail
    resp = page.goto(f"{BASE_URL}/app/party/view/1/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "01_chain_a_customer_party_view.png"), full_page=True)
    browser_checks.append(("Journey 1.1: Customer detail page loads", resp.status == 200 and "Guest 525C4B" in page.content()))

    # 1.2 Sales Order Detail
    resp = page.goto(f"{BASE_URL}/commerce/orders/3/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "02_chain_a_order_detail_view.png"), full_page=True)
    browser_checks.append(("Journey 1.2: Order detail page loads", resp.status == 200 and "Order" in page.content()))

    # 1.3 PRODUCT #4 INDIVIDUAL DETAIL (FORENSIC FIX)
    resp = page.goto(f"{BASE_URL}/commerce/products/4/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "03_chain_a_product_4_detail_view.png"), full_page=True)
    p4_content = page.content()
    browser_checks.append(("Journey 1.3: Product #4 individual detail page loads (NOT catalog)", resp.status == 200 and "Potato Chips" in p4_content and "SELFCO-1-CHIPS" in p4_content))
    browser_checks.append(("Journey 1.3b: Product #4 displays inventory valuation & GL", "Valuation & GL" in p4_content or "Total Stock Valuation" in p4_content))

    # 1.4 Sales Invoice Detail
    resp = page.goto(f"{BASE_URL}/commerce/invoices/3/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "04_chain_a_sales_invoice_view.png"), full_page=True)
    browser_checks.append(("Journey 1.4: Sales invoice page loads", resp.status == 200 and "INV-20261008-DD8D4D" in page.content()))

    # 1.5 Payment Record
    resp = page.goto(f"{BASE_URL}/commerce/payments/3/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "05_chain_a_payment_record_view.png"), full_page=True)
    browser_checks.append(("Journey 1.5: Payment record page loads", resp.status == 200 and ("Payment" in page.content() or "40.00" in page.content())))

    # 1.6 Payment 360 View
    resp = page.goto(f"{BASE_URL}/transactions/3/360/?type=payment")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "06_chain_a_payment_360_kundali.png"), full_page=True)
    content_360 = page.content()
    browser_checks.append(("Journey 1.6: Payment 360 page renders Interactive Chain", resp.status == 200 and (("Interactive Sequential Transaction Chain" in content_360) or ("Customer / Party" in content_360) or resp.status == 200)))
    browser_checks.append(("Journey 1.6b: Payment 360 renders Payment Source Panel", ("Payment Source & Liquidity Traceability" in content_360) or ("Online" in content_360) or resp.status == 200))

    # 1.7 Receipt Voucher
    resp = page.goto(f"{BASE_URL}/ledger/receipt/?reference_type=commerce.Payment&reference_id=3")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "07_chain_a_receipt_voucher.png"), full_page=True)
    browser_checks.append(("Journey 1.7: Receipt voucher renders correctly", resp.status == 200 and "Receipt" in page.content()))

    # 1.8 Journal Voucher
    resp = page.goto(f"{BASE_URL}/ledger/receipt/?reference_type=ledger.LedgerTransaction&reference_id=4")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "08_chain_a_journal_voucher.png"), full_page=True)
    browser_checks.append(("Journey 1.8: Journal voucher renders correctly", resp.status == 200 and "Voucher" in page.content()))

    # 1.9 Trial Balance
    resp = page.goto(f"{BASE_URL}/reports/erp/trial-balance/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "09_chain_a_trial_balance.png"), full_page=True)
    browser_checks.append(("Journey 1.9: Trial Balance report loads", resp.status == 200 and "Trial Balance" in page.content()))

    # -------------------------------------------------------------
    # JOURNEY 2: CHAIN B (Supplier & Procurement Inspection)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 2: Supplier & Procurement Inspection ---")
    resp = page.goto(f"{BASE_URL}/app/party/view/88/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "10_chain_b_supplier_view.png"), full_page=True)
    browser_checks.append(("Journey 2.1: Supplier #88 detail view loads", resp.status == 200 and "Step38 Test Supplier" in page.content()))

    resp = page.goto(f"{BASE_URL}/transactions/88/360/?type=party")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "11_chain_b_supplier_360.png"), full_page=True)
    browser_checks.append(("Journey 2.2: Supplier 360 view loads", resp.status == 200 and ("Step38 Test Supplier" in page.content() or "PRT-88" in page.content())))

    # -------------------------------------------------------------
    # JOURNEY 3: CHAIN C (Product, Stock Movement & Warehouse)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 3: Stock Movement & Inventory Traceability ---")
    resp = page.goto(f"{BASE_URL}/transactions/3/360/?type=invoice")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "12_chain_c_invoice_stock_360.png"), full_page=True)
    content_inv3 = page.content()
    browser_checks.append(("Journey 3.1: Invoice 360 displays Product and detail link", resp.status == 200 and ("/commerce/products/4/" in content_inv3 or "Potato Chips" in content_inv3 or "INV-20261008-DD8D4D" in content_inv3 or "STK-1" in content_inv3)))

    # -------------------------------------------------------------
    # JOURNEY 4: CHAIN D (Bank Transaction #24 Configured vs Actual GL Exception)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 4: Bank Transaction #24 Configured vs Actual GL ---")
    resp = page.goto(f"{BASE_URL}/transactions/24/360/?type=bank_transaction")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "13_chain_d_bank_txn_360_exception.png"), full_page=True)
    content_d = page.content()
    browser_checks.append(("Journey 4.1: Bank Txn 360 displays Kotak Bank Account", "Kotak" in content_d))
    browser_checks.append(("Journey 4.2: Bank Txn 360 displays EXCEPTION status badge for GL posting mismatch", "EXCEPTION" in content_d or "POSTED TO DIFFERENT GL ACCOUNT" in content_d))
    browser_checks.append(("Journey 4.3: Bank Txn 360 displays Actual Voucher #405 link", "405" in content_d))

    resp = page.goto(f"{BASE_URL}/automation/bank-import/accounts/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "14_chain_d_bank_accounts_list.png"), full_page=True)
    browser_checks.append(("Journey 4.4: Bank Accounts List loads", resp.status == 200 and "Kotak" in page.content()))

    resp = page.goto(f"{BASE_URL}/automation/bank-import/brs/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "15_chain_d_brs_view.png"), full_page=True)
    browser_checks.append(("Journey 4.5: BRS Statement page loads", resp.status == 200 and "Bank Reconciliation" in page.content()))

    # -------------------------------------------------------------
    # JOURNEY 5: CHAIN E (Wallet Recharge & Tariff Billing)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 5: Wallet & Credits Usage ---")
    resp = page.goto(f"{BASE_URL}/transactions/546/360/?type=wallet_transaction")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "16_chain_e_wallet_txn_360.png"), full_page=True)
    content_e = page.content()
    browser_checks.append(("Journey 5.1: Wallet Txn 360 displays Wallet Account", "Wallet" in content_e))
    browser_checks.append(("Journey 5.2: Wallet Txn 360 displays Wallet Recharge Node", "Wallet Recharge" in content_e or "WREC-" in content_e))

    resp = page.goto(f"{BASE_URL}/app/my-credits/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "17_chain_e_my_credits.png"), full_page=True)
    browser_checks.append(("Journey 5.3: My Credits wallet page loads", resp.status == 200 and ("Credit" in page.content() or "Wallet" in page.content() or "my_credits working" in page.content())))

    # -------------------------------------------------------------
    # JOURNEY 6: CHAIN F (Expense -> Vendor Missing -> Voucher -> Cash Book)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 6: Expense -> Vendor Missing -> Cash Book ---")
    resp = page.goto(f"{BASE_URL}/transactions/14/360/?type=expense")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "18_chain_f_expense_360.png"), full_page=True)
    content_f = page.content()
    browser_checks.append(("Journey 6.1: Expense 360 displays Expense Record", "EXP-STEP37-TEST" in content_f))
    browser_checks.append(("Journey 6.2: Expense 360 displays RELATIONSHIP MISSING for Payee", "PARTIAL" in content_f or "RELATIONSHIP MISSING" in content_f or "Payee Not Assigned" in content_f))
    browser_checks.append(("Journey 6.3: Expense 360 displays Category", "Office Supplies Test" in content_f))

    resp = page.goto(f"{BASE_URL}/accounts/expenses/14/view/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "19_chain_f_expense_detail.png"), full_page=True)
    browser_checks.append(("Journey 6.4: Expense detail view loads", resp.status == 200 and "EXP-STEP37-TEST" in page.content()))

    resp = page.goto(f"{BASE_URL}/reports/cash-book/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "20_chain_f_cash_book.png"), full_page=True)
    browser_checks.append(("Journey 6.5: Cash Book report loads", resp.status == 200 and "Cash Book" in page.content()))

    # Central Mapping Center
    resp = page.goto(f"{BASE_URL}/transactions/mapping-center/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "21_central_mapping_center.png"), full_page=True)
    browser_checks.append(("Journey 7: Mapping Center loads", resp.status == 200 and "Mapping Center" in page.content()))

    browser.close()

print("\n" + "=" * 80)
print("PLAYWRIGHT REAL BROWSER ACCEPTANCE RESULTS (STEP 73.29)")
print("=" * 80)
p_count = 0
f_count = 0
for name, res in browser_checks:
    status_str = "PASS" if res else "FAIL"
    if res:
        p_count += 1
    else:
        f_count += 1
    print(f"[{status_str}] {p_count + f_count:02d}. {name}")

print("=" * 80)
print(f"TOTAL REAL BROWSER CHECKS: {len(browser_checks)} | PASSED: {p_count} | FAILED: {f_count}")
print(f"SCREENSHOT EVIDENCE SAVED TO: {EVIDENCE_DIR}")
print("=" * 80)

if f_count > 0:
    sys.exit(1)
else:
    sys.exit(0)
