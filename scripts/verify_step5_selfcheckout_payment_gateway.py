import os
import sys

# Ensure clean isolated execution
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

import json
import hmac
import hashlib
from decimal import Decimal
from uuid import uuid4
from unittest.mock import patch

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.utils import timezone
from commerce.models import Product as CommerceProduct, Order as CommerceOrder, Invoice as CommerceInvoice, Payment as CommercePayment
from products.models import Product as POSProduct, Category as POSCategory
from selfcheckout.models import CheckoutSession, CheckoutCartItem
from vendors.models import Vendor, VendorPaymentGatewayConfig
from payments.models import PaymentTransaction
from payments.services.settlement import settle_razorpay_webhook
import selfcheckout.views as sc_views
import selfcheckout.services as sc_services
import pos.views as pos_views

User = get_user_model()

print("=" * 60)
print("STARTING STEP 5: SELF CHECKOUT PAYMENT GATEWAY VERIFICATION")
print("=" * 60)

rf = RequestFactory()

# 1. Setup Isolated Test User & Fixtures
test_user, _ = User.objects.get_or_create(
    username="Step5_SC_TestUser",
    defaults={
        "email": "step5_sc@test.local",
        "is_staff": True,
    }
)
if not test_user.check_password("TestPassword123!"):
    test_user.set_password("TestPassword123!")
    test_user.save()

test_vendor, _ = Vendor.objects.get_or_create(
    owner=test_user,
    defaults={"name": "Step5 Test Vendor", "slug": "step5vendor", "subdomain": "step5vendor", "is_active": True}
)
if not getattr(test_vendor, "subdomain", None):
    test_vendor.subdomain = "step5vendor"
    test_vendor.slug = "step5vendor"
    test_vendor.save()

test_product, _ = CommerceProduct.objects.get_or_create(
    owner=test_user,
    sku="STEP5-ITEM-01",
    defaults={
        "name": "Step5 Test Item",
        "price": Decimal("250.00"),
        "stock": 100,
        "gst_rate": Decimal("0.00"),
    }
)
test_product.stock = 100
test_product.price = Decimal("250.00")
test_product.save()

results = []

def record_test(name, passed, detail=""):
    results.append({"name": name, "passed": passed, "detail": detail})
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name}" + (f" - {detail}" if detail else ""))

# TEST 1: Kiosk GET page loads with 200 and initial payload
try:
    req = rf.get("/pos/self-checkout/")
    req.user = test_user
    req._dont_enforce_csrf_checks = True
    resp = sc_views.kiosk(req)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    record_test("1. Kiosk GET Interface", True, "Status 200 OK")
except Exception as e:
    record_test("1. Kiosk GET Interface", False, str(e))

# TEST 2: Active Checkout Session Creation & Gateway Configured Flag (Unconfigured)
try:
    VendorPaymentGatewayConfig.objects.filter(vendor=test_vendor).delete()
    session = CheckoutSession.objects.create(owner=test_user, kiosk_id=f"KIOSK-5-{uuid4().hex[:6]}")
    payload = sc_services.session_payload(session)
    assert payload["gateway_configured"] is False, f"Expected False, got {payload['gateway_configured']}"
    assert payload["gateway_provider"] is None
    record_test("2. Session Payload (Gateway Unconfigured)", True, "gateway_configured=False verified")
except Exception as e:
    record_test("2. Session Payload (Gateway Unconfigured)", False, str(e))

# TEST 3: Gateway Enabled Detection for self_checkout
key_secret = "rzp_test_step5_secret"
webhook_secret = "step5_webhook_secret"
try:
    gw_config = VendorPaymentGatewayConfig.objects.create(
        vendor=test_vendor,
        provider="razorpay",
        is_active=True,
        config={
            "key_id": "rzp_test_step5_key",
            "key_secret": key_secret,
            "webhook_secret": webhook_secret,
            "enabled_channels": {"storefront": True, "pos": True, "self_checkout": True},
        }
    )
    payload = sc_services.session_payload(session)
    assert payload["gateway_configured"] is True, f"Expected True, got {payload['gateway_configured']}"
    assert payload["gateway_provider"] == "razorpay"
    record_test("3. Session Payload (Gateway Active)", True, "gateway_configured=True verified")
except Exception as e:
    record_test("3. Session Payload (Gateway Active)", False, str(e))

# TEST 4: Cart Item Addition & Server-side Totals
try:
    sc_services.add_scan(
        session=session,
        product_id=test_product.id,
        quantity=Decimal("2.00"),
    )
    session.refresh_from_db()
    payload = sc_services.session_payload(session)
    assert payload["item_count"] == 1
    assert Decimal(payload["total"]) > Decimal("0.00")
    record_test("4. Server-side Cart & Total Calculation", True, f"1 item, total = Rs {payload['total']}")
except Exception as e:
    record_test("4. Server-side Cart & Total Calculation", False, str(e))

# TEST 5: Gateway Checkout Initiation (Pending Intent Creation)
intent_data = None
unique_order_id = f"order_step5_{uuid4().hex[:12]}"
try:
    with patch("storefront.services.payments.razorpay.initiate_razorpay_payment") as mock_initiate:
        mock_initiate.return_value = {
            "ok": True,
            "status": "created",
            "provider": "razorpay",
            "key_id": "rzp_test_step5_key",
            "razorpay_order": {
                "id": unique_order_id,
                "amount": int(Decimal(payload["total"]) * 100),
                "currency": "INR",
            }
        }
        req = rf.post(f"/pos/self-checkout/{session.session_key}/pay/", data={"method": "upi"})
        req.user = test_user
        req._dont_enforce_csrf_checks = True
        resp = sc_views.pay(req, session_key=session.session_key)
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.content}"
        intent_data = json.loads(resp.content)
        assert intent_data["ok"] is True
        assert intent_data["paid"] is False
        assert intent_data["pending"] is True
        assert "gateway_intent" in intent_data
        intent = intent_data["gateway_intent"]
        assert intent["key_id"] == "rzp_test_step5_key"
        assert intent["order_id"] == unique_order_id
        record_test("5. Gateway Checkout Intent Generation", True, f"Intent order_id={intent['order_id']}, {intent['amount']} paise")
except Exception as e:
    record_test("5. Gateway Checkout Intent Generation", False, str(e))

# TEST 6: Payment Transaction State in Database
txn = None
try:
    txn_id = intent_data["transaction_id"]
    txn = PaymentTransaction.objects.get(id=txn_id)
    assert txn.user == test_user
    assert txn.status == PaymentTransaction.Status.PENDING, f"Expected PENDING, got {txn.status}"
    assert (txn.payload or {}).get("channel") == "self_checkout"
    assert (txn.payload or {}).get("self_checkout_session_id") == session.id
    record_test("6. PaymentTransaction Record & Isolation", True, f"Txn #{txn.id} PENDING, channel=self_checkout")
except Exception as e:
    record_test("6. PaymentTransaction Record & Isolation", False, str(e))

# TEST 7: Browser Callback Proof Recording (Does NOT Settle Prematurely)
fake_payment_id = f"pay_step5_{uuid4().hex[:10]}"
try:
    valid_browser_sig = hmac.new(
        key_secret.encode("utf-8"),
        f"{unique_order_id}|{fake_payment_id}".encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    with patch("storefront.services.payments.razorpay.initiate_razorpay_payment") as mock_initiate:
        mock_initiate.return_value = {
            "ok": True,
            "status": "created",
            "provider": "razorpay",
            "key_id": "rzp_test_step5_key",
            "razorpay_order": {
                "id": unique_order_id,
                "amount": int(Decimal(payload["total"]) * 100),
                "currency": "INR",
            }
        }
        req = rf.post(f"/pos/self-checkout/{session.session_key}/pay/", data={
            "method": "razorpay",
            "gateway_order_id": unique_order_id,
            "gateway_payment_id": fake_payment_id,
            "gateway_signature": valid_browser_sig,
        })
        req.user = test_user
        req._dont_enforce_csrf_checks = True
        resp = sc_views.pay(req, session_key=session.session_key)
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.content}"
        cb_data = json.loads(resp.content)
        assert cb_data["paid"] is False, "Browser callback must NEVER mark payment as paid"
        assert cb_data["pending"] is True

    txn.refresh_from_db()
    assert txn.provider_payment_id == fake_payment_id
    session.refresh_from_db()
    assert session.status != CheckoutSession.Status.PAID, "Session must not be PAID before webhook"
    record_test("7. Browser Callback Proof Recorded (Unsettled)", True, "Proof stored, status strictly pending")
except Exception as e:
    record_test("7. Browser Callback Proof Recorded (Unsettled)", False, str(e))

# TEST 8: Payment Status Endpoint Before Settlement
try:
    req = rf.get(f"/pos/self-checkout/{session.session_key}/payment-status/")
    req.user = test_user
    resp = sc_views.payment_status(req, session_key=session.session_key)
    assert resp.status_code == 200
    st_data = json.loads(resp.content)
    assert st_data["ok"] is True
    assert st_data["paid"] is False
    record_test("8. Polling Status Endpoint (Before Settlement)", True, "Returned paid=False")
except Exception as e:
    record_test("8. Polling Status Endpoint (Before Settlement)", False, str(e))

# TEST 9: Authoritative Webhook Settlement (Signature Verification, Stock Decrement, PAID Status)
webhook_event_id = f"evt_step5_{uuid4().hex[:12]}"
raw_body_bytes = b""
valid_sig = ""
final_stock = 0
try:
    initial_stock = CommerceProduct.objects.get(id=test_product.id).stock

    webhook_payload = {
        "event": "order.paid",
        "payload": {
            "payment": {
                "entity": {
                    "id": fake_payment_id,
                    "order_id": unique_order_id,
                    "amount": int(txn.amount * 100),
                    "currency": "INR",
                    "status": "captured",
                    "method": "upi",
                }
            },
            "order": {
                "entity": {
                    "id": unique_order_id,
                }
            }
        }
    }
    raw_body_bytes = json.dumps(webhook_payload).encode("utf-8")
    valid_sig = hmac.new(webhook_secret.encode("utf-8"), raw_body_bytes, hashlib.sha256).hexdigest()

    settled_txn = settle_razorpay_webhook(
        owner=test_user,
        raw_body=raw_body_bytes,
        signature=valid_sig,
        event_id=webhook_event_id,
    )
    assert settled_txn is not None, "Webhook settlement returned None"
    assert settled_txn.status == PaymentTransaction.Status.SUCCESS, f"Txn must be SUCCESS, got {settled_txn.status}"

    session.refresh_from_db()
    assert session.status == CheckoutSession.Status.PAID, f"Session must be PAID, got {session.status}"
    assert session.invoice.status == "paid", "Invoice must be paid"
    assert session.payment_method == "razorpay"

    final_stock = CommerceProduct.objects.get(id=test_product.id).stock
    assert final_stock == initial_stock - 2, f"Stock should decrement from {initial_stock} to {initial_stock-2}, got {final_stock}"
    record_test("9. Webhook HMAC Verification & Settlement", True, f"Paid=True, Stock decremented to {final_stock}")
except Exception as e:
    record_test("9. Webhook HMAC Verification & Settlement", False, str(e))

# TEST 10: Payment Status Endpoint After Settlement
try:
    req = rf.get(f"/pos/self-checkout/{session.session_key}/payment-status/")
    req.user = test_user
    resp = sc_views.payment_status(req, session_key=session.session_key)
    assert resp.status_code == 200
    st_data = json.loads(resp.content)
    assert st_data["ok"] is True
    assert st_data["paid"] is True
    assert st_data["invoice_id"] == session.invoice_id
    assert "VERIFY-" in st_data["verification_token"]
    record_test("10. Polling Status Endpoint (After Settlement)", True, f"Returned paid=True, token={st_data['verification_token']}")
except Exception as e:
    record_test("10. Polling Status Endpoint (After Settlement)", False, str(e))

# TEST 11: Webhook Replay Idempotency
try:
    replayed_txn = settle_razorpay_webhook(
        owner=test_user,
        raw_body=raw_body_bytes,
        signature=valid_sig,
        event_id=webhook_event_id,
    )
    assert replayed_txn.status == PaymentTransaction.Status.SUCCESS
    stock_after_replay = CommerceProduct.objects.get(id=test_product.id).stock
    assert stock_after_replay == final_stock, f"Stock must not decrement again upon replay (expected {final_stock}, got {stock_after_replay})"
    record_test("11. Webhook Replay Idempotency", True, "Duplicate webhook safely ignored")
except Exception as e:
    record_test("11. Webhook Replay Idempotency", False, str(e))

# TEST 12: Invalid Webhook HMAC Signature Rejected
try:
    bad_sig = "invalid_tampered_signature_9999"
    try:
        settle_razorpay_webhook(
            owner=test_user,
            raw_body=raw_body_bytes,
            signature=bad_sig,
            event_id=f"evt_bad_{uuid4().hex[:12]}",
        )
        record_test("12. Invalid HMAC Rejection", False, "Expected error on bad signature")
    except Exception as sig_err:
        record_test("12. Invalid HMAC Rejection", True, f"Rejected with: {sig_err}")
except Exception as e:
    record_test("12. Invalid HMAC Rejection", False, str(e))

# TEST 13: Tenant Isolation (Cross-tenant Access Blocked)
try:
    other_user = User.objects.filter(username="Step5_OtherUser").first()
    if not other_user:
        other_user = User.objects.create_user(
            username="Step5_OtherUser", email="other@test.local", password="password123!"
        )
    req = rf.get(f"/pos/self-checkout/{session.session_key}/payment-status/")
    req.user = other_user
    try:
        resp = sc_views.payment_status(req, session_key=session.session_key)
        record_test("13. Tenant Isolation Enforcement", False, f"Expected 404, got status {resp.status_code}")
    except Exception:
        # Django get_object_or_404 raises Http404
        record_test("13. Tenant Isolation Enforcement", True, "Cross-tenant access blocked (Http404)")
except Exception as e:
    record_test("13. Tenant Isolation Enforcement", False, str(e))

# TEST 14: Step 4 Regression Check (POS Gateway remains functional)
try:
    pos_cat, _ = POSCategory.objects.get_or_create(slug="step5-pos-cat", defaults={"name": "Step5 POS Cat"})
    pos_prod, _ = POSProduct.objects.get_or_create(
        sku="STEP5-POS-PROD",
        defaults={
            "name": "Step5 POS Product",
            "category": pos_cat,
            "mrp": Decimal("500.00"),
            "b2c_price": Decimal("450.00"),
            "b2b_price": Decimal("400.00"),
            "wholesale_price": Decimal("380.00"),
            "gst_percent": Decimal("18.00"),
            "barcode": f"BC-{uuid4().hex[:8].upper()}",
            "track_inventory": False,
            "allow_oos": True,
            "is_active": True,
        }
    )
    pos_payload = {
        "client_ref": f"STEP5-REG-{uuid4().hex[:8].upper()}",
        "terminal_id": "TEST-POS-01",
        "price_mode": "retail",
        "customer_name": "Cash Customer",
        "discount_total": "0.00",
        "payment_mode": "cash",
        "payments": [{"mode": "cash", "amount": "450.00"}],
        "items": [{"id": pos_prod.id, "qty": 1, "unit_price": "450.00", "gst_percent": "18.00"}],
    }
    pos_req = rf.post("/api/v1/pos/checkout/", data=json.dumps(pos_payload), content_type="application/json")
    pos_req.user = test_user
    pos_req._dont_enforce_csrf_checks = True
    pos_resp = pos_views.checkout(pos_req)
    assert pos_resp.status_code == 201
    assert pos_resp.data.get("receipt_printable") is True
    record_test("14. Step 4 POS Gateway Regression Check", True, "POS Checkout remains fully functional (201 Created)")
except Exception as e:
    record_test("14. Step 4 POS Gateway Regression Check", False, str(e))

print("=" * 60)
passed_count = sum(1 for r in results if r["passed"])
total_count = len(results)
print(f"STEP 5 VERIFICATION COMPLETE: {passed_count}/{total_count} PASSED")
print("=" * 60)

if passed_count == total_count:
    sys.exit(0)
else:
    sys.exit(1)
