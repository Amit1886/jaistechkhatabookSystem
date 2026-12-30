import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.contrib.messages.storage.fallback import FallbackStorage
from bank_import.models import ConnectedBank, BankConnection, BankAccount
from bank_import.views import disconnect_bank_view, connect_bank_wizard_view
from bank_import.adapters import (
    BaseBankingAdapter,
    get_bank_adapter,
    FinvuProviderAdapter,
    FinboxProviderAdapter,
    DemoBankAdapter,
)

User = get_user_model()

def run_disconnect_and_provider_tests():
    print("================================================================")
    print("STEP 73.10: COMPREHENSIVE DISCONNECT, REVOCATION & ADAPTER TESTS")
    print("================================================================")

    rf = RequestFactory()
    user = User.objects.filter(username="Shadab").first()
    other_user = User.objects.filter(is_superuser=False).first()
    assert user is not None, "Primary test user Shadab must exist"
    assert other_user is not None, "Non-superuser test user must exist for tenant isolation"

    demo_bank = ConnectedBank.objects.filter(bank_code="DEMO_BANK").first()
    assert demo_bank is not None, "Demo bank must exist"

    # -------------------------------------------------------------
    # TEST 1: Disconnect Success (Provider Confirmed)
    # -------------------------------------------------------------
    conn_success = BankConnection.objects.create(
        owner=user,
        bank=demo_bank,
        status=BankConnection.Status.ACTIVE,
        consent_id="CONSENT_SUCCESS_TEST_01",
        auto_sync_enabled=True,
    )
    acc_success = BankAccount.objects.create(
        connection=conn_success,
        account_number_masked="XXXXXX1111",
        account_number_hash="hash_1111",
        is_active=True,
    )

    req = rf.post(
        reverse("bank_import:disconnect_bank", args=[conn_success.id]),
        data={"disconnect_reason": "Customer requested disconnection"}
    )
    req.user = user
    setattr(req, "session", {})
    setattr(req, "_messages", FallbackStorage(req))
    resp = disconnect_bank_view(req, connection_id=conn_success.id)
    assert resp.status_code == 302

    conn_success.refresh_from_db()
    acc_success.refresh_from_db()
    assert conn_success.status == BankConnection.Status.REVOKED
    assert conn_success.auto_sync_enabled is False
    assert acc_success.is_active is False
    audit = conn_success.auth_credentials.get("revocation_audit", [])
    assert len(audit) == 1
    assert audit[0]["success"] is True
    assert audit[0]["provider_status"] == "DEMO_DISCONNECTED"
    print("[PASS] Test 1: Provider Revocation Success -> REVOKED, auto_sync=False, account.is_active=False")

    # -------------------------------------------------------------
    # TEST 2: Duplicate Disconnect (Idempotency)
    # -------------------------------------------------------------
    req_dup = rf.post(
        reverse("bank_import:disconnect_bank", args=[conn_success.id]),
        data={"disconnect_reason": "Duplicate request"}
    )
    req_dup.user = user
    setattr(req_dup, "session", {})
    setattr(req_dup, "_messages", FallbackStorage(req_dup))
    resp_dup = disconnect_bank_view(req_dup, connection_id=conn_success.id)
    assert resp_dup.status_code == 302
    conn_success.refresh_from_db()
    # Audit log length must still be 1 (no duplicate mutation)
    assert len(conn_success.auth_credentials.get("revocation_audit", [])) == 1
    print("[PASS] Test 2: Duplicate Disconnect Idempotency -> Handled safely with info message")

    # -------------------------------------------------------------
    # TEST 3: Provider Error / Timeout Simulation
    # -------------------------------------------------------------
    class MockFailingAdapter(DemoBankAdapter):
        def revoke_consent(self, bank_connection, reason=""):
            raise TimeoutError("Connection to aggregator gateway timed out after 10000ms")

    # Test error handling when adapter raises exception
    conn_fail = BankConnection.objects.create(
        owner=user,
        bank=demo_bank,
        status=BankConnection.Status.ACTIVE,
        consent_id="CONSENT_FAIL_TEST_02",
        auto_sync_enabled=True,
    )
    acc_fail = BankAccount.objects.create(
        connection=conn_fail,
        account_number_masked="XXXXXX2222",
        account_number_hash="hash_2222",
        is_active=True,
    )

    import bank_import.views as bv
    orig_get_adapter = bv.get_bank_adapter
    bv.get_bank_adapter = lambda x: MockFailingAdapter()

    try:
        req_fail = rf.post(
            reverse("bank_import:disconnect_bank", args=[conn_fail.id]),
            data={"disconnect_reason": "Testing timeout handling"}
        )
        req_fail.user = user
        setattr(req_fail, "session", {})
        setattr(req_fail, "_messages", FallbackStorage(req_fail))
        resp_fail = bv.disconnect_bank_view(req_fail, connection_id=conn_fail.id)
        assert resp_fail.status_code == 302

        conn_fail.refresh_from_db()
        acc_fail.refresh_from_db()
        # Status set to FAILED / revocation_failed, auto-sync halted locally
        assert conn_fail.status == BankConnection.Status.FAILED
        assert conn_fail.auto_sync_enabled is False
        assert acc_fail.is_active is False
        fail_audit = conn_fail.auth_credentials.get("revocation_audit", [])
        assert len(fail_audit) == 1
        assert fail_audit[0]["success"] is False
        assert "timed out" in fail_audit[0]["error"]
        print("[PASS] Test 3: Provider Timeout/Error -> Status FAILED, Local Sync Halted, Retryable")
    finally:
        bv.get_bank_adapter = orig_get_adapter

    # -------------------------------------------------------------
    # TEST 4: Retry After Failed Revocation
    # -------------------------------------------------------------
    req_retry = rf.post(
        reverse("bank_import:disconnect_bank", args=[conn_fail.id]),
        data={"disconnect_reason": "Retry after timeout cleared"}
    )
    req_retry.user = user
    setattr(req_retry, "session", {})
    setattr(req_retry, "_messages", FallbackStorage(req_retry))
    resp_retry = disconnect_bank_view(req_retry, connection_id=conn_fail.id)
    assert resp_retry.status_code == 302

    conn_fail.refresh_from_db()
    assert conn_fail.status == BankConnection.Status.REVOKED
    retry_audit = conn_fail.auth_credentials.get("revocation_audit", [])
    assert len(retry_audit) == 2
    assert retry_audit[1]["success"] is True
    print("[PASS] Test 4: Retry After Failure -> Successfully transitioned from FAILED to REVOKED")

    # -------------------------------------------------------------
    # TEST 5: Cross-Tenant Security Isolation (Unauthorized Access)
    # -------------------------------------------------------------
    req_cross = rf.get(reverse("bank_import:disconnect_bank", args=[conn_success.id]))
    req_cross.user = other_user
    try:
        from django.http import Http404
        disconnect_bank_view(req_cross, connection_id=conn_success.id)
        assert False, "Should have raised Http404 for unauthorized tenant"
    except Http404:
        print("[PASS] Test 5: Cross-Tenant Isolation -> 404 Raised when accessing other tenant's connection")

    # -------------------------------------------------------------
    # TEST 6: Finvu & FinBox Contract & Blocker Checks
    # -------------------------------------------------------------
    finvu = get_bank_adapter("finvu")
    assert isinstance(finvu, FinvuProviderAdapter)
    assert finvu.is_live_ready is False
    caps = finvu.get_capabilities()
    assert caps["supports_consent_initiation"] is True
    assert caps["requires_jws_signature"] is True
    readiness_finvu = finvu.get_readiness_status()
    assert readiness_finvu["status"] == "BLOCKED — CREDENTIALS REQUIRED"
    assert "FINVU_CLIENT_API_KEY" in readiness_finvu["missing_prerequisites"]
    print(f"[PASS] Test 6A: Finvu Contract Verified: BaseURL={finvu.base_url}, Status={readiness_finvu['status']}")

    finbox = get_bank_adapter("finbox")
    assert isinstance(finbox, FinboxProviderAdapter)
    assert finbox.is_live_ready is False
    readiness_finbox = finbox.get_readiness_status()
    assert readiness_finbox["status"] == "BLOCKED — SAHAMATI REGISTRATION / API KEYS REQUIRED"
    assert "FINBOX_API_KEY" in readiness_finbox["missing_prerequisites"]
    print(f"[PASS] Test 6B: FinBox Contract Verified: BaseURL={finbox.base_url}, Status={readiness_finbox['status']}")

    # Clean up temporary test connections
    conn_success.accounts.all().delete()
    conn_success.delete()
    conn_fail.accounts.all().delete()
    conn_fail.delete()
    print("[OK] Test cleanup complete. Clean database state preserved.")

if __name__ == "__main__":
    run_disconnect_and_provider_tests()
