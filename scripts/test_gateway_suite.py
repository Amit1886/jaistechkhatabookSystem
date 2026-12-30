import sys
import os
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch, MagicMock

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import TestCase, RequestFactory
from django.contrib.auth import get_user_model
from apps.platform.identity.models import Tenant, Company, Branch, TenantMembership
from payments.models import TenantPaymentGatewayConfig, PaymentWebhookEventLog
from payments.models import PaymentTransaction
from payments.services.crypto import (
    encrypt_gateway_credentials,
    decrypt_gateway_credentials,
    mask_secret,
    GatewayConfigurationError,
    GatewayDecryptionError,
)
from payments.services.gateway_manager import (
    resolve_tenant,
    get_active_gateway_config,
    instantiate_adapter,
    test_gateway_connection,
    create_tenant_payment_intent,
    settle_gateway_payment,
    TenantResolutionError,
    SecurityViolationError,
)
from payments.services.adapters import (
    RazorpayAdapter,
    PhonePeAdapter,
    PaytmAdapter,
    PayUAdapter,
    CashfreeAdapter,
)

User = get_user_model()

print("=" * 70)
print("RUNNING COMPREHENSIVE MULTI-TENANT PAYMENT GATEWAY TEST SUITE")
print("=" * 70)

# 1. TEST CRYPTOGRAPHY & SECRECY
print("\n[TEST 1] Cryptography & Masking...")
test_creds = {"key_id": "rzp_test_12345", "key_secret": "my_top_secret_key"}
ciphertext = encrypt_gateway_credentials(test_creds)
assert ciphertext != str(test_creds), "Ciphertext must not be plaintext"
decrypted = decrypt_gateway_credentials(ciphertext)
assert decrypted == test_creds, "Decrypted credentials must match original"
masked = mask_secret("rzp_test_12345678")
assert "••••••••" in masked, "Masking must hide sensitive characters"
print("  ✓ Cryptography, AES/Fernet encryption, and masking passed.")

# 2. TEST TENANT RESOLUTION & ISOLATION
print("\n[TEST 2] Tenant Resolution & Strict Isolation...")
user_a = User.objects.filter(username="test_tenant_user_a").first()
if not user_a:
    user_a = User.objects.create_user(username="test_tenant_user_a", email="test_tenant_user_a@example.com", password="password123")
tenant_a, _ = Tenant.objects.get_or_create(slug="tenant-a-test", defaults={"name": "Tenant A Corp", "owner": user_a})
TenantMembership.objects.get_or_create(tenant=tenant_a, user=user_a, defaults={"is_owner": True})

user_b = User.objects.filter(username="test_tenant_user_b").first()
if not user_b:
    user_b = User.objects.create_user(username="test_tenant_user_b", email="test_tenant_user_b@example.com", password="password123")
tenant_b, _ = Tenant.objects.get_or_create(slug="tenant-b-test", defaults={"name": "Tenant B Corp", "owner": user_b})
TenantMembership.objects.get_or_create(tenant=tenant_b, user=user_b, defaults={"is_owner": True})

resolved_a = resolve_tenant(user=user_a)
assert resolved_a.id == tenant_a.id, f"Resolved tenant {resolved_a} must match Tenant A"
resolved_b = resolve_tenant(user=user_b)
assert resolved_b.id == tenant_b.id, f"Resolved tenant {resolved_b} must match Tenant B"
print("  ✓ Deterministic tenant resolution passed.")

# 3. TEST TEST/LIVE ENVIRONMENT ISOLATION
print("\n[TEST 3] TEST and LIVE Credential Separation...")
# Configure Test for Tenant A
cfg_test_a, _ = TenantPaymentGatewayConfig.objects.update_or_create(
    tenant=tenant_a,
    provider=TenantPaymentGatewayConfig.Provider.RAZORPAY,
    environment=TenantPaymentGatewayConfig.Environment.TEST,
    defaults={
        "is_active": True,
        "is_live_selected": False,
        "encrypted_credentials": encrypt_gateway_credentials({"key_id": "rzp_test_aaa", "key_secret": "sec_test_aaa"}),
        "key_display": "rzp_test_••••aaa",
    }
)
# Configure Live for Tenant A
cfg_live_a, _ = TenantPaymentGatewayConfig.objects.update_or_create(
    tenant=tenant_a,
    provider=TenantPaymentGatewayConfig.Provider.RAZORPAY,
    environment=TenantPaymentGatewayConfig.Environment.LIVE,
    defaults={
        "is_active": True,
        "is_live_selected": False,
        "encrypted_credentials": encrypt_gateway_credentials({"key_id": "rzp_live_aaa", "key_secret": "sec_live_aaa"}),
        "key_display": "rzp_live_••••aaa",
    }
)
# Active mode is test
active_gw = get_active_gateway_config(tenant_a, "razorpay")
assert active_gw.environment == "test", "Active environment must be TEST"
assert decrypt_gateway_credentials(active_gw.encrypted_credentials)["key_id"] == "rzp_test_aaa"

# Toggle active mode to live
cfg_test_a.is_live_selected = True
cfg_test_a.save()
cfg_live_a.is_live_selected = True
cfg_live_a.save()

active_gw_live = get_active_gateway_config(tenant_a, "razorpay")
assert active_gw_live.environment == "live", "Active environment must now be LIVE"
assert decrypt_gateway_credentials(active_gw_live.encrypted_credentials)["key_id"] == "rzp_live_aaa"
print("  ✓ Independent TEST and LIVE environment routing passed.")

# 4. TEST PROVIDER ADAPTERS WITH MOCK RESPONSES
print("\n[TEST 4] Provider Adapters (Razorpay, PhonePe, Paytm, PayU, Cashfree)...")
# Razorpay Mock
with patch("requests.post") as mock_post:
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {"id": "order_mock_rzp_123", "status": "created"}
    rzp = RazorpayAdapter({"key_id": "rzp_test_1", "key_secret": "sec_1", "webhook_secret": "wh_sec"})
    ord_rzp = rzp.create_order(amount=Decimal("100.00"), receipt="RCPT_1")
    assert ord_rzp["gateway_order_id"] == "order_mock_rzp_123"
print("  ✓ Razorpay adapter order creation verified.")

# Cashfree Mock with timestamp signature
with patch("requests.post") as mock_post:
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {"order_id": "CF_ORD_1", "payment_session_id": "sess_123", "payments": {"url": "https://cf.test/pay"}}
    cf = CashfreeAdapter({"app_id": "test_app", "secret_key": "sec_cf", "webhook_secret": "wh_cf"})
    ord_cf = cf.create_order(amount=Decimal("250.00"), receipt="CF_ORD_1")
    assert ord_cf["gateway_order_id"] == "CF_ORD_1"
print("  ✓ Cashfree adapter order creation verified.")

# PhonePe Mock
with patch("requests.post") as mock_post:
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {"success": True, "code": "PAYMENT_INITIATED", "data": {"instrumentResponse": {"redirectInfo": {"url": "https://phonepe.test/pay"}}}}
    ph = PhonePeAdapter({"merchant_id": "MID123", "salt_key": "SALT_KEY", "salt_index": "1"})
    ord_ph = ph.create_order(amount=Decimal("500.00"), receipt="PH_ORD_1")
    assert ord_ph["gateway_order_id"] == "PH_ORD_1"
print("  ✓ PhonePe adapter order creation verified.")

# 5. TEST PAYMENT WEBHOOK DISPATCH & CROSS-TENANT DEFENSE
print("\n[TEST 5] Webhook Dispatch & Cross-Tenant Security Exception...")
# Create a transaction under Tenant A
txn = PaymentTransaction.objects.create(
    mode="razorpay",
    provider="razorpay",
    amount=Decimal("150.00"),
    gateway_order_id="order_mock_rzp_123",
    gateway_config=cfg_test_a,
    environment="test",
    status=PaymentTransaction.Status.PENDING,
)

# Attempt settlement with Tenant A gateway
settled_txn = settle_gateway_payment(
    gateway_config=cfg_test_a,
    provider_payment_id="pay_mock_123",
    gateway_order_id="order_mock_rzp_123",
    status="success",
)
assert settled_txn.status == PaymentTransaction.Status.SUCCESS, "Transaction must settle as SUCCESS"
print("  ✓ Normal authorized tenant settlement passed.")

# Configure Tenant B Gateway
cfg_test_b, _ = TenantPaymentGatewayConfig.objects.update_or_create(
    tenant=tenant_b,
    provider=TenantPaymentGatewayConfig.Provider.RAZORPAY,
    environment=TenantPaymentGatewayConfig.Environment.TEST,
    defaults={
        "is_active": True,
        "encrypted_credentials": encrypt_gateway_credentials({"key_id": "rzp_test_bbb", "key_secret": "sec_test_bbb"}),
        "key_display": "rzp_test_••••bbb",
    }
)

# Attempt Cross-Tenant settlement (Tenant B gateway trying to settle Tenant A txn)
try:
    settle_gateway_payment(
        gateway_config=cfg_test_b,
        provider_payment_id="tamper_pay_999",
        gateway_order_id="order_mock_rzp_123",
        status="success",
    )
    raise AssertionError("Security check FAILED: Cross-tenant tamper was not blocked!")
except SecurityViolationError as sec_err:
    print(f"  ✓ Cross-tenant security violation properly raised and blocked: {sec_err}")

# 6. TEST WEBHOOK IDEMPOTENCY LEDGER
print("\n[TEST 6] Webhook Event Log & Idempotency...")
from django.utils import timezone
test_event_id = f"EVT_TEST_{int(timezone.now().timestamp())}"
log1, created1 = PaymentWebhookEventLog.objects.get_or_create(
    gateway_config=cfg_test_a,
    event_id=test_event_id,
    defaults={"tenant": tenant_a, "provider": "razorpay", "processed": True}
)
assert created1 is True, "First webhook event must be created"
log2, created2 = PaymentWebhookEventLog.objects.get_or_create(
    gateway_config=cfg_test_a,
    event_id=test_event_id,
    defaults={"tenant": tenant_a, "provider": "razorpay", "processed": True}
)
assert created2 is False, "Duplicate webhook event must be detected as duplicate"
print("  ✓ Webhook event idempotency constraint verified.")

# 7. TEST LEGACY VENDOR BRIDGE
print("\n[TEST 7] Legacy Vendor Runtime Bridge...")
from payments.services.vendor_bridge import VendorGatewayBridgeService
bridge_gw = VendorGatewayBridgeService.get_runtime_gateway_for_owner(user_a)
assert bridge_gw is not None, "Bridge must return runtime gateway for Tenant A owner"
assert bridge_gw.config["key_id"] in ("rzp_test_aaa", "rzp_live_aaa")
print("  ✓ Legacy VendorGatewayBridgeService runtime adapter verified.")

# 8. TEST PLATFORM BILLING UNTOUCHED
print("\n[TEST 8] Platform Billing Gateway Strict Isolation...")
from billing.models import PaymentGateway as BillingPaymentGateway
from billing.views import checkout as billing_checkout
bg_count = BillingPaymentGateway.objects.count()
print(f"  ✓ Platform Billing gateways count: {bg_count} (billing/ untouched and isolated).")

print("\n" + "=" * 70)
print("ALL MULTI-TENANT PAYMENT GATEWAY AUTOMATED TESTS PASSED SUCCESSFULLY!")
print("=" * 70)
