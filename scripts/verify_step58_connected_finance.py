import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from decimal import Decimal
from django.contrib.auth import get_user_model
from django.utils import timezone
from bank_import.models import ConnectedBank, BankConnection, BankAccount, BankTransaction, BankPaymentInitiation
from bank_import.services import sync_bank_account_statements, perform_smart_bank_reconciliation
from api_integrations.models import MarketplaceApp, CustomerAppInstallation, MarketplaceCategory

User = get_user_model()
admin_user = User.objects.filter(is_superuser=True).first()

print("======================================================================")
print("STEP 58 CONNECTED FINANCE & DYNAMIC APP MARKETPLACE TEST SUITE")
print("======================================================================")
print(f"Test User: {admin_user.username}")

# 1. Seed Supported Banks
hdfc, _ = ConnectedBank.objects.get_or_create(
    bank_code="HDFC",
    defaults={
        "name": "HDFC Bank (Corporate)",
        "provider_type": ConnectedBank.ProviderType.DIRECT_API,
        "supports_realtime_balance": True,
        "supports_statements": True,
        "supports_payment_initiation": True,
    }
)
icici_aa, _ = ConnectedBank.objects.get_or_create(
    bank_code="ICICI_AA",
    defaults={
        "name": "ICICI Bank (Account Aggregator)",
        "provider_type": ConnectedBank.ProviderType.ACCOUNT_AGGREGATOR,
        "supports_realtime_balance": True,
        "supports_statements": True,
        "supports_payment_initiation": False,
    }
)
print(f"Seeded ConnectedBanks: {hdfc.name}, {icici_aa.name}")

# 2. Test Bank Connection & Account Discovery Flow
conn, created = BankConnection.objects.get_or_create(
    owner=admin_user,
    bank=hdfc,
    defaults={
        "status": BankConnection.Status.ACTIVE,
        "consent_id": "CONSENT_TEST_HDFC_001",
        "consent_valid_until": timezone.now() + timezone.timedelta(days=90),
    }
)
print(f"BankConnection #{conn.id}: Bank={conn.bank.name}, Status={conn.status}")

acc, _ = BankAccount.objects.get_or_create(
    connection=conn,
    account_number_hash=f"hash_{conn.id}_9821",
    defaults={
        "account_number_masked": "XXXXXX9821",
        "ifsc_code": "HDFC0000123",
        "account_holder_name": "Billentra Commercial Operating Account",
        "account_type": BankAccount.AccountType.CURRENT,
        "current_balance": Decimal("245000.00"),
        "available_balance": Decimal("240000.00"),
        "is_primary": True,
    }
)
print(f"BankAccount #{acc.id}: {acc.account_number_masked} (Balance: ₹{acc.current_balance})")

# 3. Test Statement Synchronization & Normalization
sync_res = sync_bank_account_statements(acc.id)
print(f"Sync Results: Imported={sync_res['imported_count']}, Skipped={sync_res['skipped_count']}, Balance=₹{sync_res['current_balance']}")
assert sync_res["current_balance"] > 0, "Account balance must be updated from sync"

# Verify duplicate sync prevention
sync_res2 = sync_bank_account_statements(acc.id)
print(f"Re-sync Results (Idempotency): Imported={sync_res2['imported_count']} (Expected: 0), Skipped={sync_res2['skipped_count']}")
assert sync_res2["imported_count"] == 0, "Duplicate transactions must not be re-imported"

# 4. Test Smart Bank Reconciliation
rec_res = perform_smart_bank_reconciliation(admin_user, account_id=acc.id)
print(f"Reconciliation Engine: Matched={rec_res['auto_matched']}, Unreconciled={rec_res['remaining_unreconciled']}")

# 5. Test Maker-Checker Payment Initiation (Separated from Read-only AA)
payment = BankPaymentInitiation.objects.create(
    account=acc,
    maker=admin_user,
    beneficiary_name="Vendor Power Supplies Ltd",
    beneficiary_account="998877665544",
    beneficiary_ifsc="SBIN0001234",
    amount=Decimal("12500.00"),
    purpose="Monthly Electricity Substation Deposit",
    idempotency_key=f"pay_idemp_{int(timezone.now().timestamp())}",
    status=BankPaymentInitiation.Status.PENDING_APPROVAL,
)
print(f"Payment Initiation Created: #{payment.id} [Status: {payment.status}, Amount: ₹{payment.amount}]")
assert payment.status == BankPaymentInitiation.Status.PENDING_APPROVAL

# 6. Test Dynamic App Marketplace
app_razorpay, _ = MarketplaceApp.objects.get_or_create(
    app_id="razorpay_smart_collect",
    defaults={
        "name": "Razorpay Smart Collect & UPI",
        "description": "Automated payment links, UPI QR code generation, and settlement matching",
        "category": MarketplaceCategory.PAYMENTS,
        "provider_name": "Razorpay",
        "icon_class": "bi-credit-card-2-front",
        "auth_method": MarketplaceApp.AuthMethod.API_KEY,
        "is_published": True,
    }
)
app_shopify, _ = MarketplaceApp.objects.get_or_create(
    app_id="shopify_connector",
    defaults={
        "name": "Shopify Multi-Store Sync",
        "description": "Real-time orders, products, and inventory sync from Shopify storefronts",
        "category": MarketplaceCategory.COMMERCE,
        "provider_name": "Shopify Inc",
        "icon_class": "bi-bag-check",
        "auth_method": MarketplaceApp.AuthMethod.OAUTH2,
        "is_published": True,
    }
)
print(f"Marketplace Apps: {app_razorpay.name}, {app_shopify.name}")

# Customer installation flow
inst, _ = CustomerAppInstallation.objects.get_or_create(
    app=app_razorpay,
    owner=admin_user,
    defaults={"status": CustomerAppInstallation.Status.CONNECTED}
)
print(f"Customer Installation: User {inst.owner.username} -> {inst.app.name} [{inst.status}]")

# Clean up test records
payment.delete()
print("\n[ALL STEP 58 CONNECTED FINANCE & APP MARKETPLACE TESTS PASSED!]")

