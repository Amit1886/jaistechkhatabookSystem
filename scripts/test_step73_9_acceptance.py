import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import django
from decimal import Decimal

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse
from bank_import.models import ConnectedBank, BankConnection, BankAccount, BankTransaction
from bank_import.views import connect_bank_wizard_view, disconnect_bank_view
from bank_import.adapters import get_bank_adapter, FinvuProviderAdapter, FinboxProviderAdapter, DemoBankAdapter
from commerce.models import Invoice, Payment
from wallet.models import Wallet, WalletTransaction
from ledger.models import LedgerEntry, LedgerTransaction

User = get_user_model()

def test_step73_9():
    print("==================================================")
    print("STEP 73.9 ACCEPTANCE TESTS: CONNECT / DISCONNECT")
    print("==================================================")

    user = User.objects.filter(username="Shadab").first() or User.objects.filter(is_superuser=True).first()
    assert user is not None, "Test user not found"
    print(f"[OK] Test User: {user.username} (ID: {user.id})")

    rf = RequestFactory()

    # 1. Adapter readiness checks
    finvu = get_bank_adapter("finvu")
    assert isinstance(finvu, FinvuProviderAdapter)
    finvu_readiness = finvu.get_readiness_status()
    print(f"[OK] Finvu readiness: is_ready={finvu.is_live_ready}, status={finvu_readiness['status']}")
    assert finvu.is_live_ready is False, "Finvu should not be live ready without environment keys"

    finbox = get_bank_adapter("finbox")
    assert isinstance(finbox, FinboxProviderAdapter)
    finbox_readiness = finbox.get_readiness_status()
    print(f"[OK] FinBox readiness: is_ready={finbox.is_live_ready}, status={finbox_readiness['status']}")
    assert finbox.is_live_ready is False, "FinBox should not be live ready without environment keys"

    demo = get_bank_adapter("demo_adapter")
    assert isinstance(demo, DemoBankAdapter)
    assert demo.is_live_ready is True

    # 2. Test Wizard Step 1 GET
    req = rf.get(reverse("bank_import:connect_bank_wizard") + "?step=1")
    req.user = user
    resp = connect_bank_wizard_view(req)
    assert resp.status_code == 200
    print("[OK] Step 1 Bank Selection View: 200 OK")

    # 3. Test Wizard Step 2 GET (Aggregator selection)
    bank = ConnectedBank.objects.filter(is_active=True).exclude(bank_code="DEMO_BANK").first()
    assert bank is not None
    req = rf.get(reverse("bank_import:connect_bank_wizard") + f"?step=2&bank_id={bank.id}")
    req.user = user
    resp = connect_bank_wizard_view(req)
    assert resp.status_code == 200
    print(f"[OK] Step 2 Aggregator Selection View for {bank.name}: 200 OK")

    # 4. Test Wizard Step 3 Authorization with unconfigured Finvu -> Should block
    req = rf.post(
        reverse("bank_import:connect_bank_wizard"),
        data={"action": "authorize", "bank_id": bank.id, "aggregator": "finvu"}
    )
    req.user = user
    from django.contrib.messages.storage.fallback import FallbackStorage
    setattr(req, "session", {})
    setattr(req, "_messages", FallbackStorage(req))
    resp = connect_bank_wizard_view(req)
    assert resp.status_code == 302
    assert "blocked=1" in resp.url
    print(f"[OK] Live Provider Blocked Truthfully: redirected to {resp.url}")

    # 5. Test Demo Connection & Account Discovery
    demo_bank = ConnectedBank.objects.filter(bank_code="DEMO_BANK").first()
    if demo_bank:
        # Clear any existing demo connection for test isolation
        BankConnection.objects.filter(owner=user, bank=demo_bank).delete()
        req = rf.post(
            reverse("bank_import:connect_bank_wizard"),
            data={"action": "authorize", "bank_id": demo_bank.id, "aggregator": "demo_adapter"}
        )
        req.user = user
        setattr(req, "session", {})
        setattr(req, "_messages", FallbackStorage(req))
        resp = connect_bank_wizard_view(req)
        assert resp.status_code == 302
        assert "step=4" in resp.url
        print(f"[OK] Demo Account Discovery Successful: redirected to {resp.url}")

        created_conn = BankConnection.objects.filter(owner=user, bank=demo_bank, status=BankConnection.Status.ACTIVE).first()
        assert created_conn is not None
        assert created_conn.accounts.count() > 0
        account = created_conn.accounts.first()
        print(f"[OK] Created Demo Connection ID {created_conn.id} with Account {account.account_number_masked}")

        # 6. Test Disconnect GET (Confirmation Screen)
        req = rf.get(reverse("bank_import:disconnect_bank", args=[created_conn.id]))
        req.user = user
        resp = disconnect_bank_view(req, connection_id=created_conn.id)
        assert resp.status_code == 200
        print("[OK] Disconnect Confirmation GET: 200 OK")

        # 7. Test Disconnect POST (Revocation & Data Preservation)
        req = rf.post(
            reverse("bank_import:disconnect_bank", args=[created_conn.id]),
            data={"disconnect_reason": "Automated acceptance test revocation"}
        )
        req.user = user
        setattr(req, "session", {})
        setattr(req, "_messages", FallbackStorage(req))
        resp = disconnect_bank_view(req, connection_id=created_conn.id)
        assert resp.status_code == 302
        print(f"[OK] Disconnect POST: redirected to {resp.url}")

        created_conn.refresh_from_db()
        assert created_conn.status == BankConnection.Status.REVOKED
        assert created_conn.auto_sync_enabled is False
        assert "revocation_audit" in created_conn.auth_credentials
        audit_entry = created_conn.auth_credentials["revocation_audit"][-1]
        assert audit_entry["action"] == "disconnect"
        assert audit_entry["reason"] == "Automated acceptance test revocation"
        print(f"[OK] Revocation Audit logged: Provider Ref={audit_entry['provider_request_id']}, Status={audit_entry['provider_status']}")

        account.refresh_from_db()
        assert account.is_active is False
        print(f"[OK] Linked Account deactivated safely: is_active={account.is_active}")

    # 8. Check Existing Real/Sandbox Connection #6 Disconnect View Compatibility
    conn6 = BankConnection.objects.filter(id=6).first()
    if conn6:
        req = rf.get(reverse("bank_import:disconnect_bank", args=[conn6.id]))
        req.user = conn6.owner
        resp = disconnect_bank_view(req, connection_id=conn6.id)
        assert resp.status_code == 200
        print(f"[OK] Existing Connection #6 Disconnect View verified: 200 OK")

    print("\nALL STEP 73.9 FUNCTIONAL TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    test_step73_9()
