import hashlib
import hmac
import json
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from commerce.models import Product
from payments.models import PaymentTransaction
from payments.services.settlement import settle_razorpay_webhook
from selfcheckout.models import CheckoutCartItem, CheckoutSession
from selfcheckout.services import complete_checkout
from vendors.models import Vendor, VendorPaymentGatewayConfig


class SecureSelfCheckoutPaymentTests(TestCase):
    """Self-checkout uses mocked provider responses and no real credentials."""

    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="selfco-owner", email="selfco@example.test", password="x")
        self.other = user_model.objects.create_user(username="selfco-other", email="other-selfco@example.test", password="x")
        self.vendor = Vendor.objects.create(owner=self.owner, name="Self Checkout Merchant", subdomain="selfco-merchant")
        self.secret = "selfcheckout-test-webhook-secret"
        VendorPaymentGatewayConfig.objects.create(
            vendor=self.vendor, provider="razorpay", is_active=True,
            config={"key_id": "rzp_test_public", "key_secret": self.secret, "webhook_secret": self.secret,
                    "enabled_channels": {"self_checkout": True}},
        )
        self.product = Product.objects.create(owner=self.owner, name="Kiosk Item", sku="SELFCO-TEST-ITEM", price=Decimal("100.00"), stock=10)

    def _session(self, owner=None):
        owner = owner or self.owner
        session = CheckoutSession.objects.create(owner=owner, subtotal=Decimal("100.00"), total=Decimal("100.00"))
        CheckoutCartItem.objects.create(session=session, product=self.product, quantity=1, unit_price=Decimal("100.00"))
        return session

    def _provider(self):
        return {"ok": True, "key_id": "rzp_test_public", "razorpay_order": {"id": "order_selfco_1", "amount": 10000, "currency": "INR"}}

    def _captured_webhook(self, *, amount=10000, currency="INR", event_id="evt-selfco-1"):
        body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {
            "order_id": "order_selfco_1", "id": "pay_selfco_1", "amount": amount,
            "currency": currency, "status": "captured",
        }}}}).encode()
        return body, hmac.new(self.secret.encode(), body, hashlib.sha256).hexdigest(), event_id

    def _start_gateway(self, session):
        self.client.force_login(self.owner)
        with patch("storefront.services.payments.razorpay.initiate_razorpay_payment", return_value=self._provider()):
            response = self.client.post(f"/pos/self-checkout/{session.session_key}/pay/", {"method": "upi"})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_gateway_without_proof_is_pending_not_paid(self):
        session = self._session()
        response = self._start_gateway(session)
        session.refresh_from_db()
        self.assertTrue(response["pending"])
        self.assertFalse(response["paid"])
        self.assertEqual(session.status, CheckoutSession.Status.PAYMENT_PENDING)
        self.assertEqual(session.invoice.status, "unpaid")
        self.assertEqual(session.invoice.payments.count(), 0)

    def test_forged_browser_callback_never_settles(self):
        session = self._session()
        self._start_gateway(session)
        response = self.client.post(f"/pos/self-checkout/{session.session_key}/pay/", {
            "method": "razorpay", "gateway_order_id": "order_selfco_1", "gateway_payment_id": "pay_selfco_1", "gateway_signature": "forged",
        })
        self.assertEqual(response.status_code, 400)
        session.refresh_from_db()
        self.assertEqual(session.invoice.status, "unpaid")
        self.assertEqual(session.invoice.payments.count(), 0)

    def test_verified_capture_settles_once_and_decrements_stock(self):
        session = self._session()
        self._start_gateway(session)
        body, signature, event_id = self._captured_webhook()
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        session.refresh_from_db(); self.product.refresh_from_db()
        self.assertEqual(session.status, CheckoutSession.Status.PAID)
        self.assertEqual(session.invoice.status, "paid")
        self.assertEqual(session.invoice.payments.count(), 1)
        self.assertEqual(self.product.stock, 9)
        self.assertEqual(PaymentTransaction.objects.get(invoice=session.invoice).status, PaymentTransaction.Status.SUCCESS)

    def test_invalid_webhook_and_mismatch_do_not_settle(self):
        session = self._session()
        self._start_gateway(session)
        body, _, event_id = self._captured_webhook()
        with self.assertRaises(ValueError):
            settle_razorpay_webhook(owner=self.owner, raw_body=body, signature="invalid", event_id=event_id)
        body, signature, event_id = self._captured_webhook(amount=9999, event_id="evt-selfco-mismatch")
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        session.refresh_from_db()
        self.assertEqual(session.status, CheckoutSession.Status.PAYMENT_PENDING)
        self.assertEqual(session.invoice.status, "unpaid")

    def test_service_rejects_direct_gateway_completion_and_cash_remains_valid(self):
        gateway_session = self._session()
        with self.assertRaises(ValueError):
            complete_checkout(session=gateway_session, payment_method="upi")
        cash_session = self._session()
        invoice = complete_checkout(session=cash_session, payment_method="cash", payment_reference="cash-confirmed")
        cash_session.refresh_from_db()
        self.assertEqual(invoice.status, "paid")
        self.assertEqual(cash_session.status, CheckoutSession.Status.PAID)

    def test_cash_endpoint_requires_explicit_confirmation(self):
        session = self._session()
        self.client.force_login(self.owner)
        response = self.client.post(f"/pos/self-checkout/{session.session_key}/pay/", {"method": "cash"})
        self.assertEqual(response.status_code, 400)
        session.refresh_from_db()
        self.assertIsNone(session.invoice_id)

    def test_other_tenant_cannot_open_owner_session(self):
        session = self._session()
        self.client.force_login(self.other)
        response = self.client.post(f"/pos/self-checkout/{session.session_key}/pay/", {"method": "upi"})
        self.assertEqual(response.status_code, 404)
