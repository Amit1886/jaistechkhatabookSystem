import os
import sys
sys.path.insert(0, '.')
import django
import json
import hmac
import hashlib
from decimal import Decimal
from uuid import uuid4

os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.utils import timezone
from products.models import Product, Category
from commerce.models import Order as CommerceOrder, Invoice as CommerceInvoice, Payment as CommercePayment
from orders.models import Order as PlatformOrder, POSBill
from vendors.models import Vendor, VendorPaymentGatewayConfig
from payments.models import PaymentTransaction
from payments.services.settlement import settle_razorpay_webhook
import pos.views as pos_views

User = get_user_model()

print("=" * 60)
print("STARTING STEP 4: POS PAYMENT GATEWAY VERIFICATION")
print("=" * 60)

rf = RequestFactory()

# 1. Setup Isolated Test User & Fixtures
test_user = User.objects.filter(username="Step4_POS_TestUser").first()
if not test_user:
    test_user = User.objects.create_user(
        username="Step4_POS_TestUser",
        email="step4_pos@test.local",
        password="TestPassword123!",
        is_staff=True,
    )

test_vendor, _ = Vendor.objects.get_or_create(
    owner=test_user,
    defaults={"name": "Step4 Test Vendor", "slug": "step4vendor", "subdomain": "step4vendor", "is_active": True}
)
if not getattr(test_vendor, "subdomain", None):
    test_vendor.subdomain = "step4vendor"
    test_vendor.slug = "step4vendor"
    test_vendor.save()

test_cat, _ = Category.objects.get_or_create(slug="step4-test-cat", defaults={"name": "Step4 Test Category"})
test_prod, _ = Product.objects.get_or_create(
    sku="STEP4-TEST-PROD-01",
    defaults={
        "name": "Step4 Test Product",
        "category": test_cat,
        "mrp": Decimal("500.00"),
        "b2c_price": Decimal("450.00"),
        "b2b_price": Decimal("400.00"),
        "wholesale_price": Decimal("380.00"),
        "gst_percent": Decimal("18.00"),
        "track_inventory": False,
        "allow_oos": True,
        "is_active": True,
    }
)

# Test 1: POS UI view returns 200 and renders payment buttons
req = rf.get("/pos/ui/")
req.user = test_user
resp = pos_views.POSView.as_view()(req)
assert resp.status_code == 200, f"POSView returned {resp.status_code}"
content = resp.rendered_content
assert 'data-pay-mode="cash"' in content, "Cash button missing in rendered HTML"
assert 'data-pay-mode="upi"' in content, "UPI button missing in rendered HTML"
assert 'data-pay-mode="razorpay"' in content, "Razorpay button missing in rendered HTML"
print("[PASS] Test 1: POS UI view returns 200 and renders payment buttons.")

# Test 2: Checkout with Cash succeeds, creates invoice/order/bill/payment with status "paid"
cash_payload = {
    "client_ref": f"STEP4-CASH-{uuid4().hex[:8].upper()}",
    "terminal_id": "TEST-POS-01",
    "price_mode": "retail",
    "customer_name": "Cash Test Customer",
    "discount_total": "0.00",
    "payment_mode": "cash",
    "payments": [{"mode": "cash", "amount": "450.00"}],
    "items": [{"id": test_prod.id, "qty": 1, "unit_price": "450.00", "gst_percent": "18.00"}],
}
req = rf.post("/api/v1/pos/checkout/", data=json.dumps(cash_payload), content_type="application/json")
req.user = test_user
req._dont_enforce_csrf_checks = True
resp = pos_views.checkout(req)
assert resp.status_code == 201, f"Cash checkout returned {resp.status_code}: {resp.data}"
assert resp.data.get("ok") is True
assert resp.data.get("receipt_printable") is True
assert "bill_number" in resp.data
inv_id = resp.data.get("invoice_id")
invoice = CommerceInvoice.objects.get(id=inv_id)
assert invoice.status == "paid", f"Invoice status should be 'paid', got {invoice.status}"
print("[PASS] Test 2: Cash checkout creates invoice and marks it paid immediately.")

# Test 3: Checkout with Store UPI succeeds with manual reference, marks invoice "paid"
upi_payload = {
    "client_ref": f"STEP4-UPI-{uuid4().hex[:8].upper()}",
    "terminal_id": "TEST-POS-01",
    "price_mode": "retail",
    "customer_name": "Store UPI Customer",
    "discount_total": "0.00",
    "payment_mode": "upi",
    "payments": [{"mode": "upi", "amount": "450.00"}],
    "items": [{"id": test_prod.id, "qty": 1, "unit_price": "450.00", "gst_percent": "18.00"}],
}
req = rf.post("/api/v1/pos/checkout/", data=json.dumps(upi_payload), content_type="application/json")
req.user = test_user
req._dont_enforce_csrf_checks = True
resp = pos_views.checkout(req)
assert resp.status_code == 201, f"UPI checkout returned {resp.status_code}: {resp.data}"
assert resp.data.get("receipt_printable") is True
inv_upi = CommerceInvoice.objects.get(id=resp.data.get("invoice_id"))
assert inv_upi.status == "paid"
print("[PASS] Test 3: Store UPI checkout succeeds as cashier-verified manual tender.")

# Test 4: Checkout with Razorpay without active gateway returns 400 Bad Request
VendorPaymentGatewayConfig.objects.filter(vendor=test_vendor, provider="razorpay").delete()
gw_payload = {
    "client_ref": f"STEP4-GW-{uuid4().hex[:8].upper()}",
    "terminal_id": "TEST-POS-01",
    "price_mode": "retail",
    "customer_name": "Gateway Customer",
    "discount_total": "0.00",
    "payment_mode": "razorpay",
    "payments": [{"mode": "razorpay", "amount": "450.00"}],
    "items": [{"id": test_prod.id, "qty": 1, "unit_price": "450.00", "gst_percent": "18.00"}],
}
req = rf.post("/api/v1/pos/checkout/", data=json.dumps(gw_payload), content_type="application/json")
req.user = test_user
req._dont_enforce_csrf_checks = True
resp = pos_views.checkout(req)
assert resp.status_code == 400, f"Expected 400 when gateway unconfigured, got {resp.status_code}"
assert "No active Razorpay gateway is enabled" in str(resp.data.get("detail", ""))
print("[PASS] Test 4: Checkout with unconfigured Razorpay gracefully blocks with 400.")

# Test 5: Checkout with Razorpay with active gateway returns 201 Created with payment_pending=True, receipt_printable=False, and valid gateway_intent
from unittest.mock import patch

gw_config = VendorPaymentGatewayConfig.objects.create(
    vendor=test_vendor,
    provider="razorpay",
    is_active=True,
    config={
        "key_id": "rzp_test_POSKey123",
        "key_secret": "POSSecret456Key",
        "webhook_secret": "POSWebhookSecret789",
        "enabled_channels": {"storefront": True, "pos": True, "b2b": False},
    }
)

with patch("storefront.services.payments.razorpay.initiate_razorpay_payment") as mock_initiate:
    unique_order_id = f"order_pos_mock_{uuid4().hex[:10]}"
    # 450 + 18% GST (81.00) = 531.00 -> 53100 paise
    mock_initiate.return_value = {
        "ok": True,
        "status": "created",
        "provider": "razorpay",
        "key_id": "rzp_test_POSKey123",
        "razorpay_order": {
            "id": unique_order_id,
            "amount": 53100,
            "currency": "INR",
            "status": "created",
        }
    }
    req = rf.post("/api/v1/pos/checkout/", data=json.dumps(gw_payload), content_type="application/json")
    req.user = test_user
    req._dont_enforce_csrf_checks = True
    resp = pos_views.checkout(req)
assert resp.status_code == 201, f"Expected 201 for gateway checkout, got {resp.status_code}: {resp.data}"
assert resp.data.get("payment_pending") is True
assert resp.data.get("receipt_printable") is False
txn_id = resp.data.get("transaction_id")
intent = resp.data.get("gateway_intent")
assert intent is not None, "Missing gateway_intent"
assert intent["key_id"] == "rzp_test_POSKey123"
assert intent["currency"] == "INR"
assert intent["amount"] == 53100  # 531.00 * 100 paise
order_id = intent["order_id"]
print("[PASS] Test 5: Gateway checkout initiates pending transaction and returns intent.")

# Test 6: gateway_callback successfully records signature proof without premature settlement
secret = "POSSecret456Key"
msg = f"{order_id}|pay_test_pos_001".encode("utf-8")
browser_sig = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()

callback_payload = {
    "transaction_id": txn_id,
    "razorpay_order_id": order_id,
    "razorpay_payment_id": "pay_test_pos_001",
    "razorpay_signature": browser_sig,
}
req = rf.post("/api/v1/pos/gateway-callback/", data=json.dumps(callback_payload), content_type="application/json")
req.user = test_user
req._dont_enforce_csrf_checks = True
resp = pos_views.gateway_callback(req)
assert resp.status_code == 200, f"gateway_callback returned {resp.status_code}: {resp.data}"
assert resp.data.get("payment_pending") is True
assert resp.data.get("receipt_printable") is False
txn = PaymentTransaction.objects.get(id=txn_id)
assert txn.status != PaymentTransaction.Status.SUCCESS, "Transaction should NOT be marked SUCCESS on browser callback alone!"
print("[PASS] Test 6: Gateway callback records signature proof securely without premature settlement.")

# Test 7: Webhook settlement (settle_razorpay_webhook) with valid HMAC marks invoice "paid" and txn.status = SUCCESS
webhook_event = {
    "event": "order.paid",
    "payload": {
        "payment": {
            "entity": {
                "id": "pay_test_pos_001",
                "order_id": order_id,
                "amount": intent["amount"],
                "currency": "INR",
                "status": "captured",
                "method": "upi",
            }
        },
        "order": {
            "entity": {
                "id": order_id,
                "amount": intent["amount"],
                "currency": "INR",
                "status": "paid",
            }
        }
    }
}
raw_payload = json.dumps(webhook_event).encode("utf-8")
valid_signature = hmac.new(b"POSWebhookSecret789", raw_payload, hashlib.sha256).hexdigest()

settled_txn = settle_razorpay_webhook(owner=test_user, raw_body=raw_payload, signature=valid_signature)
assert settled_txn is not None, "Webhook settlement returned None"
assert settled_txn.id == txn_id, f"Expected txn {txn_id}, got {settled_txn.id}"
assert settled_txn.status == PaymentTransaction.Status.SUCCESS, f"Expected SUCCESS, got {settled_txn.status}"
txn.refresh_from_db()
assert txn.status == PaymentTransaction.Status.SUCCESS
assert txn.invoice.status == "paid"
print("[PASS] Test 7: Webhook settlement verifies HMAC, updates transaction to SUCCESS, and marks invoice paid.")

# Test 8: payment_status endpoint now reflects settled payment and allows receipt printing
req = rf.get(f"/api/v1/pos/payment-status/{txn_id}/")
req.user = test_user
resp = pos_views.payment_status(req, transaction_id=txn_id)
assert resp.status_code == 200, f"payment_status returned {resp.status_code}"
assert resp.data.get("receipt_printable") is True
assert resp.data.get("payment_status") == PaymentTransaction.Status.SUCCESS
print("[PASS] Test 8: payment_status endpoint permits receipt printing once webhook settlement succeeds.")

# Test 9: Webhook duplicate replay is idempotent
replayed_txn = settle_razorpay_webhook(owner=test_user, raw_body=raw_payload, signature=valid_signature)
assert replayed_txn.id == txn_id
print("[PASS] Test 9: Webhook replay is completely idempotent.")

# Test 10: Regression check: Product List and Warehouse List actions remain functional
from commerce.views import product_list, warehouse_list
req = rf.get("/commerce/products/")
req.user = test_user
resp = product_list(req)
assert resp.status_code == 200, f"Product list regression error: {resp.status_code}"

req = rf.get("/commerce/warehouses/")
req.user = test_user
resp = warehouse_list(req)
assert resp.status_code == 200, f"Warehouse list regression error: {resp.status_code}"
print("[PASS] Test 10: Regression check passed (Product List and Warehouse List remain healthy).")

# Clean up temporary test fixtures
gw_config.delete()
print("\n" + "=" * 60)
print("ALL 10 VERIFICATION TESTS PASSED SUCCESSFULLY! (100%)")
print("=" * 60)
