import hashlib
import hmac

from django.test import SimpleTestCase

from storefront.store_views import _razorpay_signature_is_valid


class RazorpayCheckoutSignatureTests(SimpleTestCase):
    def test_accepts_a_valid_checkout_signature(self):
        secret = "test-secret"
        order_id = "order_test123"
        payment_id = "pay_test123"
        signature = hmac.new(
            secret.encode("utf-8"),
            f"{order_id}|{payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        self.assertTrue(
            _razorpay_signature_is_valid(
                key_secret=secret,
                order_id=order_id,
                payment_id=payment_id,
                signature=signature,
            )
        )

    def test_rejects_an_invalid_checkout_signature(self):
        self.assertFalse(
            _razorpay_signature_is_valid(
                key_secret="test-secret",
                order_id="order_test123",
                payment_id="pay_test123",
                signature="not-a-valid-signature",
            )
        )
