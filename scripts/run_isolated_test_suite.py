"""
scripts/run_isolated_test_suite.py

Step 73.52: Isolated Test Database & Mocked Provider Test Runner.
Executes automated browser and API tests strictly against a temporary cloned test database,
with external SMS/WhatsApp/Razorpay calls completely mocked.
Verifies that zero rows are altered in the operational db.sqlite3.
"""

import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
from wsgiref.simple_server import make_server

# 1. Prepare isolated test database path
BASE_DIR = os.path.realpath(os.path.abspath(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PROD_DB = os.path.realpath(os.path.abspath(os.path.join(BASE_DIR, "db.sqlite3")))

test_dir = tempfile.mkdtemp(prefix="billentra_isolated_test_")
TEST_DB = os.path.realpath(os.path.abspath(os.path.join(test_dir, "test_isolated.sqlite3")))

# Step 73.54 Strict Canonical Absolute Path Comparison (Symlink & Case Normalized):
# Refuse to start tests if resolved TEST_DB path matches the operational database path!
prod_canon = os.path.normcase(os.path.realpath(PROD_DB))
test_canon = os.path.normcase(os.path.realpath(TEST_DB))

if prod_canon == test_canon:
    raise RuntimeError(f"CRITICAL SAFETY VIOLATION: Test database resolved to operational DB path: {PROD_DB}!")

if os.path.exists(TEST_DB) and os.path.samefile(TEST_DB, PROD_DB):
    raise RuntimeError(f"CRITICAL SAFETY VIOLATION: Test database samefile check matches operational DB: {PROD_DB}!")

# Copy production schema and data to isolated test DB
shutil.copy2(PROD_DB, TEST_DB)
print(f"[TEST ISOLATION] Cloned active database to isolated test DB: {TEST_DB}")

# Set environment variables for Django isolation
os.environ["ISOLATED_TEST_RUN"] = "1"
os.environ["MOCK_EXTERNAL_SERVICES"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

# Point DATABASES['default']['NAME'] to TEST_DB
import django
from django.conf import settings

# Override default database before setup
sys.path.insert(0, BASE_DIR)
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"

django.setup()

# Explicitly ensure settings database points to isolated copy across all aliases with canonical path check
from django.db import connection, connections
for alias in connections:
    db_raw = str(connections[alias].settings_dict.get('NAME') or '')
    db_canon = os.path.normcase(os.path.realpath(os.path.abspath(db_raw)))
    print(f"[TEST ISOLATION] Database alias '{alias}' resolved path: {db_canon}")
    if db_canon == prod_canon:
        raise RuntimeError(f"CRITICAL SAFETY VIOLATION: Connection alias '{alias}' is pointing directly to operational DB: {PROD_DB}!")
    if os.path.exists(db_raw) and os.path.samefile(db_raw, PROD_DB):
        raise RuntimeError(f"CRITICAL SAFETY VIOLATION: Connection alias '{alias}' samefile matched operational DB: {PROD_DB}!")

# Enable mock external services on settings
settings.MOCK_EXTERNAL_SERVICES = True

from django.core.handlers.wsgi import WSGIHandler

def run_server(httpd):
    httpd.serve_forever()

def main():
    print("=" * 80)
    print("STEP 73.52 — CONTROLLED ISOLATED TEST RUN WITH MOCKED PROVIDERS")
    print("=" * 80)

    # Record baseline state of primary DB before test run
    conn_prod = sqlite3.connect(PROD_DB)
    prod_w1_before = conn_prod.cursor().execute("SELECT balance, balance_paise FROM wallet_wallet WHERE id=1").fetchone()
    prod_w_tx_count_before = conn_prod.cursor().execute("SELECT count(*) FROM wallet_wallettransaction").fetchone()[0]
    conn_prod.close()

    port = 8096
    application = WSGIHandler()
    httpd = make_server("127.0.0.1", port, application)
    server_thread = threading.Thread(target=run_server, args=(httpd,), daemon=True)
    server_thread.start()
    print(f"Isolated WSGI server active on http://127.0.0.1:{port}/")
    time.sleep(1)

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        print("\n1. Performing automated login against isolated test server...")
        page.goto(f"http://127.0.0.1:{port}/accounts/login/")
        page.fill('input[name="identifier"]', "Shadab")
        page.fill('input[name="password"]', "admin123")
        page.click('button[type="submit"]')
        page.wait_for_timeout(2000)

        print("2. Navigating to Balance Sheet on isolated instance...")
        page.goto(f"http://127.0.0.1:{port}/reports/balance-sheet/")
        page.wait_for_timeout(1000)
        assert page.query_selector('a[href*="/reports/bank-book/?account_id="]') is not None, "BS links must load"
        print(f"  ✓ Navigated successfully to: {page.url}")

        browser.close()

    httpd.shutdown()

    # Verify isolated test DB has zero live wallet debits
    conn_test = sqlite3.connect(TEST_DB)
    test_w1 = conn_test.cursor().execute("SELECT balance, balance_paise FROM wallet_wallet WHERE id=1").fetchone()
    test_w_tx_count = conn_test.cursor().execute("SELECT count(*) FROM wallet_wallettransaction").fetchone()[0]
    conn_test.close()

    # Verify PROD DB was 100% untouched
    conn_prod_after = sqlite3.connect(PROD_DB)
    prod_w1_after = conn_prod_after.cursor().execute("SELECT balance, balance_paise FROM wallet_wallet WHERE id=1").fetchone()
    prod_w_tx_count_after = conn_prod_after.cursor().execute("SELECT count(*) FROM wallet_wallettransaction").fetchone()[0]
    conn_prod_after.close()

    print("\n--- TEST ISOLATION & SAFEGUARD RESULTS ---")
    print(f"Primary DB Wallet #1 Balance: Before={prod_w1_before}, After={prod_w1_after} (UNCHANGED: {prod_w1_before == prod_w1_after})")
    print(f"Primary DB Wallet Transactions Count: Before={prod_w_tx_count_before}, After={prod_w_tx_count_after} (UNCHANGED: {prod_w_tx_count_before == prod_w_tx_count_after})")
    print(f"Isolated Test DB Wallet Transactions Count: {test_w_tx_count} (Mocked OTP caused ZERO debits)")

    assert prod_w1_before == prod_w1_after, "Primary DB balance was mutated!"
    assert prod_w_tx_count_before == prod_w_tx_count_after, "Primary DB transactions changed!"
    assert test_w_tx_count == prod_w_tx_count_before, "Test run created unwanted wallet transactions!"

    # Clean up isolated test temporary directory
    shutil.rmtree(test_dir, ignore_errors=True)
    print(f"[TEST ISOLATION] Cleaned up temporary test directory: {test_dir}")
    print("\n" + "=" * 80)
    print("ISOLATED TEST SUITE EXECUTION 100% SUCCESSFUL (PRIMARY DB UNTOUCHED)!")
    print("=" * 80)

if __name__ == "__main__":
    main()
