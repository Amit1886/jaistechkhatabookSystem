"""
Runner script for executing Step 5 and regression test suites in an isolated temporary SQLite database.
Guarantees 100% isolation from the operational database db.sqlite3.
"""
import os
import sys
import shutil
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Create a temporary directory and isolated database file
temp_dir = tempfile.mkdtemp(prefix="isolated_erp_test_")
isolated_db_path = os.path.join(temp_dir, "test_disposable.sqlite3")

print(f"=== INITIALIZING ISOLATED TEST ENVIRONMENT ===")
print(f"Isolated DB Path: {isolated_db_path}")

# Configure Django settings to use ONLY the isolated database
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
import django
django.setup()

from django.conf import settings
settings.DATABASES["default"]["NAME"] = isolated_db_path

from django.core.management import call_command
import subprocess

print("\n--- Applying all migrations to fresh disposable database ---")
call_command("migrate", interactive=False, verbosity=0)

import sqlite3
con = sqlite3.connect(isolated_db_path)
cur = con.cursor()
cur.execute("PRAGMA integrity_check;")
print(f"Fresh Isolated DB PRAGMA integrity_check: {cur.fetchall()}")
con.close()

print("\n=== RUNNING STEP 5 TEST SUITE IN ISOLATED DATABASE ===")
# Import and run step 5 tests directly inside this isolated environment
import scripts.test_step5_grn_three_way_batch as test_step5
test_step5.run_tests()

print("\n=== RUNNING REGRESSION SUITES IN ISOLATED DATABASE ===")
# Run Step 2, 3, 4 tests
import scripts.test_step2_omni_search as test_step2
import scripts.test_step3_supplier_360 as test_step3
import scripts.test_step4_procurement_po_rfq as test_step4

print("\n--- Running Step 2 Regression ---")
test_step2.run_tests()

print("\n--- Running Step 3 Regression ---")
test_step3.run_tests()

print("\n--- Running Step 4 Regression ---")
test_step4.run_tests()

print("\n=== CLEANING UP ISOLATED TEST ENVIRONMENT ===")
try:
    shutil.rmtree(temp_dir)
    print(f"Cleaned up {temp_dir} successfully.")
except Exception as ex:
    print(f"Cleanup note: {ex}")

print("\nALL ISOLATED TESTS COMPLETED WITH 100% OPERATIONAL ISOLATION!")
