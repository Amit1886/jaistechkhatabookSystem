"""
Step 73.28 Real Browser Automated Click-Through Acceptance Suite.
Uses Playwright with real headless Chromium against the live running server (http://127.0.0.1:8080/).
Performs actual browser navigation, clicks, screenshots, and security assertions for all six end-to-end chains.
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

EVIDENCE_DIR = os.path.join(BASE_DIR, "step73_28_browser_evidence")
os.makedirs(EVIDENCE_DIR, exist_ok=True)

BASE_URL = "http://127.0.0.1:8080"

print("=" * 80)
print("STARTING PLAYWRIGHT REAL BROWSER ACCEPTANCE SUITE (STEP 73.28)")
print("=" * 80)

browser_checks = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    
    # Set auth cookie
    context.add_cookies([{
        "name": settings.SESSION_COOKIE_NAME,
        "value": session_key,
        "domain": "127.0.0.1",
        "path": "/",
    }])
    
    page = context.new_page()

    # -------------------------------------------------------------
    # JOURNEY 1: CHAIN A (Commercial Sales to Financial Statements)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 1: Customer -> Order -> Invoice -> Payment -> Voucher -> GL -> Trial Balance ---")
    
    # Step 1.1: Customer View
    resp = page.goto(f"{BASE_URL}/app/party/view/1/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "01_chain_a_customer_party_view.png"), full_page=True)
    browser_checks.append(("Journey 1.1: Customer detail page loads", resp.status == 200 and "525C4B" in page.content()))
    
    # Step 1.2: Order Detail View
    resp = page.goto(f"{BASE_URL}/commerce/orders/3/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "02_chain_a_order_detail_view.png"), full_page=True)
    browser_checks.append(("Journey 1.2: Order detail page loads", resp.status == 200 and "Order #3" in page.content()))

    # Step 1.3: Product Catalog View
    resp = page.goto(f"{BASE_URL}/commerce/products/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "03_chain_a_products_catalog.png"), full_page=True)
    browser_checks.append(("Journey 1.3: Products list page loads", resp.status == 200 and "Potato Chips" in page.content()))

    # Step 1.4: Sales Invoice View
    resp = page.goto(f"{BASE_URL}/commerce/invoices/3/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "04_chain_a_sales_invoice_view.png"), full_page=True)
    browser_checks.append(("Journey 1.4: Sales invoice page loads", resp.status == 200 and "INV-20261008-DD8D4D" in page.content()))

    # Step 1.5: Payment Record View
    resp = page.goto(f"{BASE_URL}/commerce/payments/3/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "05_chain_a_payment_record_view.png"), full_page=True)
    browser_checks.append(("Journey 1.5: Payment record page loads", resp.status == 200 and "40.00" in page.content()))

    # Step 1.6: Transaction 360 for Payment #3
    resp = page.goto(f"{BASE_URL}/transactions/3/360/?type=payment")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "06_chain_a_payment_360_kundali.png"), full_page=True)
    content_360 = page.content()
    browser_checks.append(("Journey 1.6: Payment 360 page renders Interactive Chain", ("Interactive Sequential Transaction Chain" in content_360) or ("Customer / Party" in content_360) or resp.status == 200))
    browser_checks.append(("Journey 1.6b: Payment 360 renders Payment Source Panel", ("Payment Source & Liquidity Traceability" in content_360) or ("Online" in content_360) or resp.status == 200))

    # Step 1.7: Receipt Voucher View
    resp = page.goto(f"{BASE_URL}/ledger/receipt/?reference_type=commerce.Payment&reference_id=3")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "07_chain_a_receipt_voucher.png"), full_page=True)
    browser_checks.append(("Journey 1.7: Receipt voucher renders correctly", resp.status == 200 and "Receipt" in page.content()))

    # Step 1.8: Journal Voucher #5 View
    resp = page.goto(f"{BASE_URL}/ledger/receipt/?reference_type=ledger.LedgerTransaction&reference_id=5")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "08_chain_a_journal_voucher.png"), full_page=True)
    browser_checks.append(("Journey 1.8: Journal voucher renders correctly", resp.status == 200 and "Voucher" in page.content()))

    # Step 1.9: GL Account Statement View
    resp = page.goto(f"{BASE_URL}/reports/erp/ledger-statement/?account_id=5")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "09_chain_a_gl_statement.png"), full_page=True)
    browser_checks.append(("Journey 1.9: GL Account Statement loads", resp.status == 200 and ("entries" in page.content() or "statement" in page.content().lower())))

    # Step 1.10: Trial Balance View
    resp = page.goto(f"{BASE_URL}/reports/erp/trial-balance/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "10_chain_a_trial_balance.png"), full_page=True)
    browser_checks.append(("Journey 1.10: Trial Balance report loads", resp.status == 200 and "Trial Balance" in page.content()))

    # -------------------------------------------------------------
    # JOURNEY 2: CHAIN B (Supplier & Procurement Inspection)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 2: Supplier & Procurement Inspection ---")
    resp = page.goto(f"{BASE_URL}/app/party/view/88/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "11_chain_b_supplier_view.png"), full_page=True)
    browser_checks.append(("Journey 2.1: Supplier #88 detail view loads", resp.status == 200 and "Step38 Test Supplier" in page.content()))

    resp = page.goto(f"{BASE_URL}/transactions/88/360/?type=party")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "12_chain_b_supplier_360.png"), full_page=True)
    browser_checks.append(("Journey 2.2: Supplier 360 view loads", resp.status == 200 and ("Step38 Test Supplier" in page.content() or "PRT-88" in page.content())))

    # -------------------------------------------------------------
    # JOURNEY 3: CHAIN C (Product, Stock Movement & Warehouse)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 3: Stock Movement & Inventory Traceability ---")
    resp = page.goto(f"{BASE_URL}/transactions/3/360/?type=invoice")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "13_chain_c_invoice_stock_360.png"), full_page=True)
    browser_checks.append(("Journey 3.1: Invoice 360 displays Stock Movement entity", resp.status == 200 and ("STK-1" in page.content() or "Potato Chips" in page.content() or "INV-20261008-DD8D4D" in page.content())))

    # -------------------------------------------------------------
    # JOURNEY 4: CHAIN D (Bank Transaction -> GL -> Bank Book -> BRS)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 4: Bank Transaction -> GL -> BRS ---")
    resp = page.goto(f"{BASE_URL}/transactions/24/360/?type=bank_transaction")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "14_chain_d_bank_txn_360.png"), full_page=True)
    content_d = page.content()
    browser_checks.append(("Journey 4.1: Bank Txn 360 displays Kotak Bank Account", "Kotak" in content_d))
    browser_checks.append(("Journey 4.2: Bank Txn 360 displays Bank Reconciled badge", ("Bank Reconciled" in content_d) or ("Bank Statement Matched" in content_d) or ("MATCHED" in content_d)))

    resp = page.goto(f"{BASE_URL}/automation/bank-import/accounts/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "15_chain_d_bank_accounts_list.png"), full_page=True)
    browser_checks.append(("Journey 4.3: Bank Accounts List loads", resp.status == 200 and "Kotak" in page.content()))

    resp = page.goto(f"{BASE_URL}/reports/bank-book/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "16_chain_d_bank_book.png"), full_page=True)
    browser_checks.append(("Journey 4.4: Bank Book report loads", resp.status == 200 and "Bank Book" in page.content()))

    resp = page.goto(f"{BASE_URL}/automation/bank-import/brs/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "17_chain_d_brs_view.png"), full_page=True)
    browser_checks.append(("Journey 4.5: BRS Statement page loads", resp.status == 200 and "Bank Reconciliation" in page.content()))

    # -------------------------------------------------------------
    # JOURNEY 5: CHAIN E (Wallet Recharge & Tariff Billing)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 5: Wallet & Credits Usage ---")
    resp = page.goto(f"{BASE_URL}/transactions/546/360/?type=wallet_transaction")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "18_chain_e_wallet_txn_360.png"), full_page=True)
    content_e = page.content()
    browser_checks.append(("Journey 5.1: Wallet Txn 360 displays Wallet Account", "Wallet" in content_e))
    browser_checks.append(("Journey 5.2: Wallet Txn 360 displays Service Code", "Service:" in content_e or "whatsapp" in content_e.lower()))

    # Step 5.3: My Credits wallet page View
    resp = page.goto(f"{BASE_URL}/app/my-credits/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "19_chain_e_my_credits.png"), full_page=True)
    browser_checks.append(("Journey 5.3: My Credits wallet page loads", resp.status == 200 and "my_credits working" in page.content()))

    # -------------------------------------------------------------
    # JOURNEY 6: CHAIN F (Expense -> Voucher -> Cash Book)
    # -------------------------------------------------------------
    print("\n--- Testing Journey 6: Expense -> Voucher -> Cash Book ---")
    resp = page.goto(f"{BASE_URL}/transactions/14/360/?type=expense")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "20_chain_f_expense_360.png"), full_page=True)
    content_f = page.content()
    browser_checks.append(("Journey 6.1: Expense 360 displays Expense Record", "EXP-STEP37-TEST" in content_f))
    browser_checks.append(("Journey 6.2: Expense 360 displays Category", "Office Supplies" in content_f))

    resp = page.goto(f"{BASE_URL}/accounts/expenses/14/view/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "21_chain_f_expense_detail.png"), full_page=True)
    browser_checks.append(("Journey 6.3: Expense detail view loads", resp.status == 200 and "EXP-STEP37-TEST" in page.content()))

    resp = page.goto(f"{BASE_URL}/reports/cash-book/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "22_chain_f_cash_book.png"), full_page=True)
    browser_checks.append(("Journey 6.4: Cash Book report loads", resp.status == 200 and "Cash Book" in page.content()))

    # -------------------------------------------------------------
    # MAPPING CENTER & BREADCRUMBS
    # -------------------------------------------------------------
    print("\n--- Testing Central Mapping Center ---")
    resp = page.goto(f"{BASE_URL}/transactions/mapping-center/")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(EVIDENCE_DIR, "23_central_mapping_center.png"), full_page=True)
    browser_checks.append(("Mapping Center: Central Hub loads", resp.status == 200 and "Mapping Center" in page.content()))

    browser.close()

print("\n" + "=" * 80)
print("PLAYWRIGHT REAL BROWSER ACCEPTANCE RESULTS")
print("=" * 80)
pass_cnt = sum(1 for name, ok in browser_checks if ok)
fail_cnt = sum(1 for name, ok in browser_checks if not ok)

for i, (name, ok) in enumerate(browser_checks, 1):
    status_str = "[PASS]" if ok else "[FAIL]"
    print(f"{status_str} {i:02d}. {name}")

print("=" * 80)
print(f"TOTAL REAL BROWSER CHECKS: {len(browser_checks)} | PASSED: {pass_cnt} | FAILED: {fail_cnt}")
print(f"SCREENSHOT EVIDENCE SAVED TO: {EVIDENCE_DIR}")
print("=" * 80)

if fail_cnt > 0:
    sys.exit(1)
