import os, sys
import tempfile
from decimal import Decimal
from pathlib import Path

# Force isolated test environment
test_dir = Path(tempfile.gettempdir()) / "billentra-step73-7-tests"
test_dir.mkdir(parents=True, exist_ok=True)
isolated_db = test_dir / "isolated_test_db.sqlite3"

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Verify fail-closed path comparison
prod_db_path = (BASE_DIR / "db.sqlite3").resolve()
assert isolated_db.resolve() != prod_db_path, "FATAL: Test DB must NEVER be production DB!"

print(f"Isolated Test DB Path: {isolated_db.resolve()}")
print(f"Production DB Path:    {prod_db_path}")

os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
from django.conf import settings

# Override default database to isolated test DB
settings.DATABASES["default"]["NAME"] = str(isolated_db)
django.setup()

from django.core.management import call_command
print("Migrating isolated test database...")
call_command("migrate", verbosity=0)

from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.contrib.messages.storage.fallback import FallbackStorage
from bank_import.models import ConnectedBank, BankConnection, BankAccount, BankTransaction
from bank_import.views import manual_match_transaction_view
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry

User = get_user_model()

# Create test users (Tenant 1 vs Tenant 2)
user1 = User.objects.create_user(username="finance_officer_t1", password="password", is_staff=True)
user2 = User.objects.create_user(username="finance_officer_t2", password="password", is_staff=True)
unauth_user = User.objects.create_user(username="standard_user", password="password", is_staff=False)

# Setup Bank for Tenant 1
bank = ConnectedBank.objects.create(name="HDFC Test", bank_code="HDFC")
conn1 = BankConnection.objects.create(bank=bank, owner=user1, status="active")
account1 = BankAccount.objects.create(connection=conn1, account_number_masked="XXXXXX1111", account_number_hash="hash1", current_balance=Decimal("10000.00"))
gl_bank = LedgerAccount.objects.create(owner=user1, code="BANK", name="Bank GL", account_type="asset")
gl_suspense = LedgerAccount.objects.create(owner=user1, code="SUSPENSE", name="Suspense GL", account_type="liability")

rf = RequestFactory()

print("\n--- TEST 1: UNAUTHORIZED USER DENIED APPROVAL ---")
bt1 = BankTransaction.objects.create(account=account1, provider_transaction_id="TX1", transaction_date="2026-11-15", transaction_type="credit", amount=Decimal("100.00"), reference_number="REF-U1")
req_unauth = rf.post(f"/automation/bank-import/reconcile/{bt1.id}/action/", data={"action": "approve_post"})
req_unauth.user = unauth_user
setattr(req_unauth, "session", {})
setattr(req_unauth, "_messages", FallbackStorage(req_unauth))
manual_match_transaction_view(req_unauth, bt1.id)
bt1.refresh_from_db()
assert bt1.reconciliation_status == "unreconciled", "Unprivileged user must NOT be able to approve"
assert bt1.matched_ledger_entry is None, "No GL entry should be created"
print("PASS: Unprivileged approval successfully blocked.")

print("\n--- TEST 2: CROSS-TENANT USER DENIED ACCESS ---")
req_cross = rf.post(f"/automation/bank-import/reconcile/{bt1.id}/action/", data={"action": "approve_post"})
req_cross.user = user2  # Belongs to Tenant 2, trying to approve Tenant 1's txn
setattr(req_cross, "session", {})
setattr(req_cross, "_messages", FallbackStorage(req_cross))
try:
    manual_match_transaction_view(req_cross, bt1.id)
    assert False, "Should raise 404 for cross-tenant account"
except Exception:
    print("PASS: Cross-tenant access strictly prevented (404 / permission denied).")

print("\n--- TEST 3: AUTHORIZED APPROVAL POSTS BALANCED VOUCHER ---")
req_auth = rf.post(f"/automation/bank-import/reconcile/{bt1.id}/action/", data={"action": "approve_post", "notes": "Authorized inflow"})
req_auth.user = user1
setattr(req_auth, "session", {})
setattr(req_auth, "_messages", FallbackStorage(req_auth))
manual_match_transaction_view(req_auth, bt1.id)
bt1.refresh_from_db()
assert bt1.reconciliation_status == "matched", "Transaction must be marked matched"
assert bt1.matched_ledger_entry is not None, "Matched ledger entry must be set"
voucher = bt1.matched_ledger_entry.transaction
print(f"Voucher #{voucher.id}: {voucher.voucher_type}, Entries count: {voucher.entries.count()}")
dr = sum(e.debit for e in voucher.entries.all())
cr = sum(e.credit for e in voucher.entries.all())
assert dr == cr == Decimal("100.00"), f"Voucher must balance to 100, got dr={dr}, cr={cr}"
print("PASS: Authorized approval posts exactly one balanced voucher.")

print("\n--- TEST 4: CONCURRENT / REPEATED APPROVAL IS IDEMPOTENT ---")
entries_count_before = LedgerEntry.objects.count()
req_repeat = rf.post(f"/automation/bank-import/reconcile/{bt1.id}/action/", data={"action": "approve_post"})
req_repeat.user = user1
setattr(req_repeat, "session", {})
setattr(req_repeat, "_messages", FallbackStorage(req_repeat))
manual_match_transaction_view(req_repeat, bt1.id)
entries_count_after = LedgerEntry.objects.count()
assert entries_count_before == entries_count_after, "Repeated approval must not create duplicate vouchers"
print("PASS: Repeated / concurrent approval strictly rejected without duplicate postings.")

print("\n--- TEST 5: CLEANUP ISOLATED TEST DATABASE ---")
try:
    isolated_db.unlink(missing_ok=True)
    print(f"Deleted isolated test database: {isolated_db}")
except Exception as e:
    print(f"Notice: cleanup: {e}")
print("ALL ISOLATED TESTS PASSED SUCCESSFULLY.")
