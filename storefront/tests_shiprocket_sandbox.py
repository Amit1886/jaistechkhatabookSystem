from unittest.mock import MagicMock, patch
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from vendors.models import Vendor, VendorShippingProviderConfig
from storefront.services.shipping.sandbox import check_serviceability


class ShiprocketSandboxTests(SimpleTestCase):
    def setUp(self):
        self.config = {"sandbox_mode": True, "sandbox_api_base": "https://sandbox.example.test", "email": "api@example.test", "password": "rotated"}
        self.data = {"pickup_postcode": "110030", "delivery_postcode": "122002", "weight": "2", "cod": "1"}

    def test_disabled_mode_fails_closed(self):
        result, status = check_serviceability(config={}, data=self.data)
        self.assertEqual(status, 409); self.assertFalse(result["ok"])

    @override_settings(SHIPROCKET_SANDBOX_ALLOWED_HOSTS="sandbox.example.test")
    @patch("storefront.services.shipping.sandbox.requests.get")
    @patch("storefront.services.shipping.sandbox.requests.post")
    def test_serviceability_parses_mocked_provider_result(self, post, get):
        login=MagicMock(ok=True); login.json.return_value={"token":"token"}; post.return_value=login
        response=MagicMock(ok=True); response.json.return_value={"available_courier_companies":[{"courier_name":"Mock Courier","rate":12}]}; get.return_value=response
        result, status = check_serviceability(config=self.config, data=self.data)
        self.assertEqual(status, 200); self.assertTrue(result["ok"]); self.assertEqual(result["couriers"][0]["courier_name"], "Mock Courier")

    @override_settings(SHIPROCKET_SANDBOX_ALLOWED_HOSTS="sandbox.example.test")
    def test_production_and_untrusted_hosts_are_rejected_without_http(self):
        with patch("storefront.services.shipping.sandbox.requests.post") as post:
            config=dict(self.config, sandbox_api_base="https://apiv2.shiprocket.in")
            result, status=check_serviceability(config=config, data=self.data)
        self.assertEqual(status,409); self.assertFalse(result["ok"]); post.assert_not_called()

    @override_settings(SHIPROCKET_SANDBOX_ALLOWED_HOSTS="sandbox.example.test")
    @patch("storefront.services.shipping.sandbox.requests.post")
    def test_rejected_credentials_are_reported_without_provider_body(self, post):
        response = MagicMock(ok=False, status_code=401, text="sensitive provider detail")
        post.return_value = response
        result, status = check_serviceability(config=self.config, data=self.data)
        self.assertEqual(status, 502)
        self.assertIn("email or password", result["message"])
        self.assertNotIn("sensitive provider detail", result["message"])

    @override_settings(SHIPROCKET_SANDBOX_ALLOWED_HOSTS="sandbox.example.test")
    @patch("storefront.services.shipping.sandbox.requests.post")
    def test_invalid_auth_request_is_classified_without_body(self, post):
        post.return_value = MagicMock(ok=False, status_code=422, text="provider details")
        result, status = check_serviceability(config=self.config, data=self.data)
        self.assertEqual(status, 502)
        self.assertIn("API-user email/password", result["message"])
        self.assertNotIn("provider details", result["message"])


class ShiprocketSandboxEndpointTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="sandbox-owner", password="safe-test-password")
        self.other = user_model.objects.create_user(username="sandbox-other", password="safe-test-password")
        self.vendor = Vendor.objects.create(owner=self.owner, name="Sandbox Vendor", subdomain="sandbox-vendor")
        self.config = VendorShippingProviderConfig.objects.create(
            vendor=self.vendor, provider="shiprocket", is_active=True,
            config={"sandbox_mode": True, "sandbox_api_base": "https://sandbox.example.test", "email": "api@example.test", "password": "rotated"},
        )
        self.url = reverse("vendor-shiprocket-sandbox-serviceability", kwargs={"subdomain": self.vendor.subdomain})
        self.payload = {"pickup_postcode": "110030", "delivery_postcode": "122002", "weight": "2", "cod": "1"}

    @patch("storefront.services.shipping.sandbox.check_serviceability", return_value=({"ok": True, "couriers": [], "empty": True}, 200))
    def test_owner_can_run_read_only_sandbox_check(self, mocked):
        self.client.force_login(self.owner)
        response = self.client.post(self.url, self.payload)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        mocked.assert_called_once()

    def test_other_tenant_is_denied(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(self.url, self.payload).status_code, 403)

    def test_disabled_shiprocket_is_denied_before_provider_call(self):
        self.config.is_active = False
        self.config.save(update_fields=["is_active"])
        self.client.force_login(self.owner)
        with patch("storefront.services.shipping.sandbox.check_serviceability") as mocked:
            response = self.client.post(self.url, self.payload)
        self.assertEqual(response.status_code, 403)
        mocked.assert_not_called()
