from django.test import SimpleTestCase, override_settings

from billing.models import PaymentGateway
from billing.views import _razorpay_credentials


class RazorpayConfigurationTests(SimpleTestCase):
    @override_settings(
        RAZORPAY_MODE="test",
        RAZORPAY_KEY_ID="rzp_test_example",
        RAZORPAY_KEY_SECRET="test-secret",
    )
    def test_test_mode_accepts_test_key(self):
        key_id, key_secret = _razorpay_credentials(PaymentGateway())

        self.assertEqual(key_id, "rzp_test_example")
        self.assertEqual(key_secret, "test-secret")

    @override_settings(
        RAZORPAY_MODE="test",
        RAZORPAY_KEY_ID="rzp_live_example",
        RAZORPAY_KEY_SECRET="test-secret",
    )
    def test_test_mode_rejects_live_key(self):
        with self.assertRaisesMessage(ValueError, "rzp_test_"):
            _razorpay_credentials(PaymentGateway())
