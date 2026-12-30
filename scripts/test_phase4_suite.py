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

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from apps.platform.identity.models import Tenant, Company, Branch, TenantMembership
from payments.models import PaymentGatewayProvider, TenantPaymentGatewayConfig, PaymentTransaction
from payments.services.payment_orchestrator import UniversalPaymentOrchestrator
from commerce.models import Invoice, Order

User = get_user_model()
shadab = User.objects.get(username="Shadab")

print("=" * 70)
print("TESTING PHASE 4 UNIVERSAL CHECKOUT & SMART ROUTING SUITE")
print("=" * 70)

# 1. TEST GLOBAL GATEWAY REGISTRY
print("\n[PHASE 4.1] Testing Global Gateway Registry & Signup URLs...")
rzp_provider = PaymentGatewayProvider.objects.filter(provider_code="razorpay").first()
assert rzp_provider is not None, "Razorpay provider must be seeded"
assert "IN" in rzp_provider.supported_countries
assert "INR" in rzp_provider.supported_currencies

# Test Platform Admin signup URL modification without code change
rzp_provider.signup_url = "https://razorpay.com/partners/billentra/"
rzp_provider.save()
rzp_provider.refresh_from_db()
assert rzp_provider.signup_url == "https://razorpay.com/partners/billentra/", "Admin must be able to change signup URL dynamically"
print("  ✓ Platform Admin Global Registry & Dynamic Signup URL verified.")

# 2. TEST SMART MULTI-CURRENCY & COUNTRY FILTERING
print("\n[PHASE 4.2] Testing Country & Currency Smart Routing...")
methods_inr = UniversalPaymentOrchestrator.get_eligible_payment_methods(
    user=shadab, currency="INR", country="IN"
)
assert len(methods_inr) > 0, "Active tenant must have eligible payment methods for INR/IN"
print(f"  ✓ Eligible methods for INR/IN: {[m['provider'] for m in methods_inr]}")

methods_usd = UniversalPaymentOrchestrator.get_eligible_payment_methods(
    user=shadab, currency="USD", country="US"
)
# Razorpay in registry supports USD; PhonePe & Paytm only support INR
usd_providers = [m["provider"] for m in methods_usd]
assert "phonepe" not in usd_providers, "PhonePe must be excluded for USD transactions"
assert "paytm" not in usd_providers, "Paytm must be excluded for USD transactions"
print("  ✓ Strict currency & country filtering passed (INR-only gateways properly excluded).")

# 3. TEST UNIVERSAL CHECKOUT ORCHESTRATION
print("\n[PHASE 4.3] Testing Universal Checkout Session Creation...")
with patch("payments.services.adapters.razorpay_adapter.RazorpayAdapter.create_order") as mock_rzp:
    mock_rzp.return_value = {
        "gateway_order_id": "order_univ_test_888",
        "amount": Decimal("500.00"),
        "currency": "INR",
        "key_id": "rzp_test_key",
        "payment_link": "https://rzp.io/i/test",
    }
    checkout_res = UniversalPaymentOrchestrator.initiate_checkout(
        amount=Decimal("500.00"),
        currency="INR",
        user=shadab,
        channel="universal_test"
    )
    assert checkout_res["success"] is True
    assert checkout_res["gateway_order_id"] == "order_univ_test_888"
    txn = PaymentTransaction.objects.get(id=checkout_res["transaction_id"])
    assert txn.status == PaymentTransaction.Status.PENDING
    assert txn.amount == Decimal("500.00")
print("  ✓ Universal checkout initiator created pending transaction correctly.")

# 4. TEST OPERATIONS CENTER VIEWS
print("\n[PHASE 4.4] Testing Payment Operations Center Dashboard...")
client = Client()
client.force_login(shadab)
resp_ops = client.get(reverse("company:payment_operations"))
assert resp_ops.status_code == 200, f"Expected 200, got {resp_ops.status_code}"
assert "Global Payment Operations Center" in resp_ops.content.decode("utf-8")
assert "Total Transactions" in resp_ops.content.decode("utf-8")
print("  ✓ Payment Operations Center dashboard successfully rendered with real metrics.")

# 5. TEST RECONCILIATION & REFUND ORCHESTRATION
print("\n[PHASE 4.5] Testing Transaction Reconciliation & Safe Refund...")
with patch("payments.services.adapters.razorpay_adapter.RazorpayAdapter.fetch_payment_status") as mock_status:
    mock_status.return_value = {"status": "success", "amount": Decimal("500.00"), "currency": "INR"}
    rec_res = UniversalPaymentOrchestrator.reconcile_transaction(txn.id)
    assert rec_res["success"] is True
    txn.refresh_from_db()
    assert txn.status == PaymentTransaction.Status.SUCCESS, "Reconciled txn must transition to SUCCESS"
print("  ✓ Automated status reconciliation via provider API passed.")

with patch("payments.services.adapters.razorpay_adapter.RazorpayAdapter.refund_payment") as mock_refund:
    mock_refund.return_value = {"id": "rfnd_test_123", "status": "processed"}
    ref_res = UniversalPaymentOrchestrator.execute_refund(
        transaction_id=txn.id,
        reason="Duplicate charge reversal",
        user=shadab
    )
    assert ref_res["success"] is True
    txn.refresh_from_db()
    assert txn.status == PaymentTransaction.Status.REFUNDED
print("  ✓ Safe refund orchestration via provider adapter passed.")

# 6. TEST UNIVERSAL REST APIS
print("\n[PHASE 4.6] Testing Universal Payment APIs...")
resp_api_avail = client.get("/api/v1/payments/gateways/available/")
assert resp_api_avail.status_code == 200, f"Expected 200, got {resp_api_avail.status_code}"
data_avail = resp_api_avail.json()
assert data_avail.get("ok") is True
assert "payment_methods" in data_avail
print("  ✓ GET /api/v1/payments/gateways/available/ returned valid JSON payload.")

print("\n" + "=" * 70)
print("ALL PHASE 4 WORLDWIDE PAYMENT ORCHESTRATION TESTS PASSED!")
print("=" * 70)
