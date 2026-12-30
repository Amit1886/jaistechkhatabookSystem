import hashlib
import hmac
import json
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from commerce.models import Invoice, Order
from khataapp.models import Party
from ledger.models import LedgerTransaction
from ledger.services.posting import post_payment
from payments.models import PaymentTransaction
from payments.services.settlement import PaymentError, create_razorpay_intent, record_browser_signature, settle_razorpay_webhook
from portal.models import PaymentLink
from vendors.models import Vendor, VendorPaymentGatewayConfig


class SecurePaymentSettlementTests(TestCase):
    """Gateway calls are mocked; this suite never uses merchant credentials."""

    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="merchant", email="merchant@example.test", password="x")
        self.other = user_model.objects.create_user(username="other", email="other@example.test", password="x")
        self.vendor = Vendor.objects.create(owner=self.owner, name="Merchant", subdomain="merchant")
        self.secret = "test-secret"
        VendorPaymentGatewayConfig.objects.create(
            vendor=self.vendor, provider="razorpay", is_active=True,
            config={"key_id": "rzp_test_public", "key_secret": self.secret, "webhook_secret": self.secret,
                    "enabled_channels": {"pos": True, "payment_links": True}},
        )
        party = Party.objects.create(owner=self.owner, name="Customer", party_type="customer")
        self.order = Order.objects.create(owner=self.owner, party=party, status="pending", order_type="SALE")
        self.invoice = Invoice.objects.create(order=self.order, amount=Decimal("100.00"), status="unpaid")

    def _intent(self, key="test-intent"):
        provider_result = {"ok": True, "key_id": "rzp_test_public", "razorpay_order": {"id": "order_test_1", "amount": 10000, "currency": "INR"}}
        with patch("storefront.services.payments.razorpay.initiate_razorpay_payment", return_value=provider_result):
            return create_razorpay_intent(owner=self.owner, invoice=self.invoice, amount="100.00", channel="pos", idempotency_key=key)

    def _webhook(self, event="payment.captured", amount=10000, event_id="evt-1"):
        body = json.dumps({"event": event, "payload": {"payment": {"entity": {"order_id": "order_test_1", "id": "pay_test_1", "amount": amount, "currency": "INR", "status": "captured"}}}}).encode()
        signature = hmac.new(self.secret.encode(), body, hashlib.sha256).hexdigest()
        return body, signature, event_id

    def _refund_webhook(self, *, amount=10000, currency="INR", refund_id="rfnd_test_1", payment_id="pay_test_1", event_id="evt-refund-1"):
        body = json.dumps({"event": "refund.processed", "payload": {"refund": {"entity": {
            "id": refund_id, "payment_id": payment_id, "amount": amount,
            "currency": currency, "status": "processed",
        }}}}).encode()
        signature = hmac.new(self.secret.encode(), body, hashlib.sha256).hexdigest()
        return body, signature, event_id

    def test_invalid_browser_signature_never_settles(self):
        txn, _ = self._intent()
        with self.assertRaises(PaymentError):
            record_browser_signature(transaction_id=txn.id, owner=self.owner, order_id="order_test_1", payment_id="pay_test_1", signature="bad")
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "unpaid")
        self.assertEqual(self.invoice.payments.count(), 0)

    def test_invalid_webhook_signature_never_settles(self):
        self._intent()
        body, _, event_id = self._webhook()
        with self.assertRaises(PaymentError):
            settle_razorpay_webhook(owner=self.owner, raw_body=body, signature="bad", event_id=event_id)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "unpaid")
        self.assertEqual(self.invoice.payments.count(), 0)

    def test_captured_webhook_is_idempotent_and_posts_once(self):
        txn, _ = self._intent()
        body, signature, event_id = self._webhook()
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        txn.refresh_from_db(); self.invoice.refresh_from_db()
        self.assertEqual(txn.status, PaymentTransaction.Status.SUCCESS)
        self.assertEqual(self.invoice.status, "paid")
        self.assertEqual(self.invoice.payments.count(), 1)

    def test_amount_mismatch_fails_without_payment_entry(self):
        txn, _ = self._intent()
        body, signature, event_id = self._webhook(amount=9999)
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        txn.refresh_from_db(); self.invoice.refresh_from_db()
        self.assertEqual(txn.status, PaymentTransaction.Status.FAILED)
        self.assertEqual(self.invoice.status, "unpaid")
        self.assertEqual(self.invoice.payments.count(), 0)

    def test_payment_link_cannot_cross_tenants(self):
        link = PaymentLink.objects.create(owner=self.other, invoice=self.invoice, token="x" * 32, amount=Decimal("100.00"))
        response = self.client.get(f"/portal/pay/{link.token}/")
        self.assertEqual(response.status_code, 404)

    def test_payment_link_browser_callback_stays_pending_until_capture_webhook(self):
        link = PaymentLink.objects.create(owner=self.owner, invoice=self.invoice, token="p" * 32, amount=Decimal("100.00"))
        provider_result = {"ok": True, "key_id": "rzp_test_public", "razorpay_order": {"id": "order_test_1", "amount": 10000, "currency": "INR"}}
        with patch("storefront.services.payments.razorpay.initiate_razorpay_payment", return_value=provider_result):
            response = self.client.post(f"/portal/pay/{link.token}/")
        self.assertEqual(response.status_code, 200)
        callback_signature = hmac.new(self.secret.encode(), b"order_test_1|pay_test_1", hashlib.sha256).hexdigest()
        callback = self.client.post(f"/portal/pay/{link.token}/gateway-callback/", {
            "razorpay_order_id": "order_test_1", "razorpay_payment_id": "pay_test_1", "razorpay_signature": callback_signature,
        })
        self.assertEqual(callback.status_code, 200)
        self.invoice.refresh_from_db(); link.refresh_from_db()
        self.assertEqual(self.invoice.status, "unpaid")
        self.assertNotEqual(link.status, PaymentLink.Status.PAID)
        body, signature, event_id = self._webhook()
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        self.invoice.refresh_from_db(); link.refresh_from_db()
        self.assertEqual(self.invoice.status, "paid")
        self.assertEqual(link.status, PaymentLink.Status.PAID)

    def test_invalid_refund_webhook_never_changes_financial_state(self):
        self._intent()
        body, signature, event_id = self._webhook()
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        refund_body, _, refund_event = self._refund_webhook()
        with self.assertRaises(PaymentError):
            settle_razorpay_webhook(owner=self.owner, raw_body=refund_body, signature="bad", event_id=refund_event)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "paid")
        self.assertEqual(self.invoice.payments.count(), 1)

    def test_partial_then_full_refund_preserves_payment_audit_and_reconciles_invoice(self):
        txn, _ = self._intent()
        body, signature, event_id = self._webhook()
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        partial_body, partial_signature, partial_event = self._refund_webhook(amount=4000, refund_id="rfnd_partial", event_id="evt-partial")
        settle_razorpay_webhook(owner=self.owner, raw_body=partial_body, signature=partial_signature, event_id=partial_event)
        txn.refresh_from_db(); self.invoice.refresh_from_db()
        self.assertEqual(txn.status, PaymentTransaction.Status.SUCCESS)
        self.assertEqual(self.invoice.status, "unpaid")
        self.assertEqual(list(self.invoice.payments.values_list("amount", flat=True)), [Decimal("100.00"), Decimal("-40.00")])
        full_body, full_signature, full_event = self._refund_webhook(amount=6000, refund_id="rfnd_rest", event_id="evt-full")
        settle_razorpay_webhook(owner=self.owner, raw_body=full_body, signature=full_signature, event_id=full_event)
        txn.refresh_from_db(); self.invoice.refresh_from_db()
        self.assertEqual(txn.status, PaymentTransaction.Status.REFUNDED)
        self.assertEqual(self.invoice.status, "unpaid")
        self.assertEqual(self.invoice.payments.count(), 3)

    def test_duplicate_refund_is_idempotent_and_posts_one_reversal(self):
        self._intent()
        body, signature, event_id = self._webhook()
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        refund_body, refund_signature, refund_event = self._refund_webhook()
        settle_razorpay_webhook(owner=self.owner, raw_body=refund_body, signature=refund_signature, event_id=refund_event)
        settle_razorpay_webhook(owner=self.owner, raw_body=refund_body, signature=refund_signature, event_id=refund_event)
        self.assertEqual(self.invoice.payments.filter(reference="refund:rfnd_test_1").count(), 1)

    def test_refund_currency_amount_and_original_payment_must_match(self):
        txn, _ = self._intent()
        body, signature, event_id = self._webhook()
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        bad_currency, sig, event = self._refund_webhook(currency="USD", event_id="evt-currency")
        with self.assertRaises(PaymentError):
            settle_razorpay_webhook(owner=self.owner, raw_body=bad_currency, signature=sig, event_id=event)
        too_large, sig, event = self._refund_webhook(amount=10001, event_id="evt-too-large")
        with self.assertRaises(PaymentError):
            settle_razorpay_webhook(owner=self.owner, raw_body=too_large, signature=sig, event_id=event)
        wrong_payment, sig, event = self._refund_webhook(payment_id="pay_not_this_merchant", event_id="evt-wrong-payment")
        self.assertIsNone(settle_razorpay_webhook(owner=self.owner, raw_body=wrong_payment, signature=sig, event_id=event))
        txn.refresh_from_db(); self.invoice.refresh_from_db()
        self.assertEqual(txn.status, PaymentTransaction.Status.SUCCESS)
        self.assertEqual(self.invoice.payments.count(), 1)

    def test_refund_reversal_posts_one_inverse_credit_note(self):
        self._intent()
        body, signature, event_id = self._webhook()
        settle_razorpay_webhook(owner=self.owner, raw_body=body, signature=signature, event_id=event_id)
        refund_body, refund_signature, refund_event = self._refund_webhook()
        settle_razorpay_webhook(owner=self.owner, raw_body=refund_body, signature=refund_signature, event_id=refund_event)
        refund_payment = self.invoice.payments.get(reference="refund:rfnd_test_1")
        # The production signal schedules this after commit.  Invoke the same
        # idempotent posting service directly inside TestCase's outer txn.
        post_payment(refund_payment.id)
        post_payment(refund_payment.id)
        credit_note = LedgerTransaction.objects.get(
            owner=self.owner, voucher_type=LedgerTransaction.VoucherType.CREDIT_NOTE,
            reference_type="commerce.Payment", reference_id=refund_payment.id,
        )
        self.assertEqual(credit_note.entries.count(), 2)
        self.assertEqual(credit_note.total_debit, Decimal("100.00"))
        self.assertEqual(credit_note.total_credit, Decimal("100.00"))
