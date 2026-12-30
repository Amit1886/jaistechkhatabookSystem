import os, sys
import sqlite3
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from django.http import Http404
from bank_import.models import BankAccount, BankTransaction
from bank_import.views import manual_match_transaction_view
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()
account = BankAccount.objects.filter(connection__owner=shadab).first()
rf = RequestFactory()

print("=== RUNNING DIRECT SECURITY AUDIT IN SAFE ATOMIC ROLLBACK ===")
from django.db import transaction

# Test 1: Cross-tenant isolation (user who doesn't own the bank account gets 404)
with transaction.atomic():
    other_user = User.objects.create_user(username="tenant_attacker_x", email="tenant_attacker_x@example.com", password="password")
    bt = BankTransaction.objects.create(
        account=account,
        provider_transaction_id="TX_SEC_TEST_ISOLATION",
        transaction_date="2026-11-16",
        transaction_type="credit",
        amount=Decimal("123.45"),
        reference_number="REF-SEC-001"
    )
    req = rf.post(f"/automation/bank-import/reconcile/{bt.id}/action/", data={"action": "approve_post"})
    req.user = other_user
    setattr(req, "session", {})
    setattr(req, "_messages", FallbackStorage(req))
    try:
        manual_match_transaction_view(req, bt.id)
        assert False, "Should raise Http404 for cross-tenant unauthorized user"
    except Http404:
        print("PASS [1/5]: Cross-tenant access strictly blocked with Http404.")
    transaction.set_rollback(True)

# Test 2: Unprivileged user (same tenant but no staff/superuser/permission)
with transaction.atomic():
    unprivileged_member = User.objects.create_user(username="regular_clerk_y", email="regular_clerk_y@example.com", password="password")
    bt = BankTransaction.objects.create(
        account=account,
        provider_transaction_id="TX_SEC_TEST_UNAUTH",
        transaction_date="2026-11-16",
        transaction_type="credit",
        amount=Decimal("123.45"),
        reference_number="REF-SEC-002"
    )
    # simulate unprivileged by setting user.is_staff=False, is_superuser=False
    unprivileged_member.is_staff = False
    unprivileged_member.is_superuser = False
    # If connection owner matches, but user lacks ledger permissions
    account.connection.owner = unprivileged_member
    account.connection.save()

    req = rf.post(f"/automation/bank-import/reconcile/{bt.id}/action/", data={"action": "approve_post"})
    req.user = unprivileged_member
    setattr(req, "session", {})
    setattr(req, "_messages", FallbackStorage(req))
    resp = manual_match_transaction_view(req, bt.id)
    bt.refresh_from_db()
    assert bt.reconciliation_status == "unreconciled", "Unprivileged staff check failed"
    assert bt.matched_ledger_entry is None, "LedgerEntry must not be created by unprivileged user"
    print("PASS [2/5]: Non-staff / non-finance member approval strictly blocked by RBAC.")
    transaction.set_rollback(True)

# Test 3: Authorized Finance User approval posts a perfectly balanced voucher
with transaction.atomic():
    bt = BankTransaction.objects.create(
        account=account,
        provider_transaction_id="TX_SEC_TEST_AUTH",
        transaction_date="2026-11-16",
        transaction_type="credit",
        amount=Decimal("500.00"),
        reference_number="REF-SEC-VALID"
    )
    req = rf.post(f"/automation/bank-import/reconcile/{bt.id}/action/", data={"action": "approve_post", "notes": "Audited test approval"})
    req.user = shadab
    setattr(req, "session", {})
    setattr(req, "_messages", FallbackStorage(req))
    resp = manual_match_transaction_view(req, bt.id)
    bt.refresh_from_db()
    assert bt.reconciliation_status == "matched", f"Expected matched, got {bt.reconciliation_status}"
    assert bt.matched_ledger_entry is not None, "Expected matched_ledger_entry to be set"
    v = bt.matched_ledger_entry.transaction
    assert v.total_debit == Decimal("500.00") and v.total_credit == Decimal("500.00"), "Voucher must be strictly balanced"
    print(f"PASS [3/5]: Authorized approval successfully created balanced Voucher #{v.id} (Dr: {v.total_debit}, Cr: {v.total_credit}).")

    # Test 4: Idempotency - duplicate approval request must NOT create second voucher
    req2 = rf.post(f"/automation/bank-import/reconcile/{bt.id}/action/", data={"action": "approve_post", "notes": "Duplicate click"})
    req2.user = shadab
    setattr(req2, "session", {})
    setattr(req2, "_messages", FallbackStorage(req2))
    resp2 = manual_match_transaction_view(req2, bt.id)
    # Check that entries count has not doubled
    assert v.entries.count() == 2, f"Entries should remain 2, found {v.entries.count()}"
    print("PASS [4/5]: Idempotency verified. Duplicate approval request safely ignored without duplicate voucher.")
    transaction.set_rollback(True)

# Test 5: UPI20261115992 Unallocated settlement inflow cannot be approved without gateway advisory
with transaction.atomic():
    bt_unallocated = BankTransaction.objects.create(
        account=account,
        provider_transaction_id="TX_SEC_TEST_UPI",
        transaction_date="2026-11-16",
        transaction_type="credit",
        amount=Decimal("4500.00"),
        reference_number="UPI20261115992"
    )
    req = rf.post(f"/automation/bank-import/reconcile/{bt_unallocated.id}/action/", data={"action": "approve_post"})
    req.user = shadab
    setattr(req, "session", {})
    setattr(req, "_messages", FallbackStorage(req))
    resp = manual_match_transaction_view(req, bt_unallocated.id)
    bt_unallocated.refresh_from_db()
    assert bt_unallocated.reconciliation_status == "unreconciled", "UPI20261115992 must NOT be approved without advisory"
    assert bt_unallocated.matched_ledger_entry is None, "No voucher allowed without gateway advisory"
    print("PASS [5/5]: Unallocated settlement inflow UPI20261115992 strictly blocked from premature GL approval.")
    transaction.set_rollback(True)

print("=== ALL 5 SECURITY POSTING & IDEMPOTENCY TESTS PASSED IN ATOMIC ROLLBACK ===")
