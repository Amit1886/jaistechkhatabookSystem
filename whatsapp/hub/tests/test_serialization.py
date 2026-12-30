"""
whatsapp.hub.tests.test_serialization
=======================================
Tests that credentials never appear in serialized API responses.

Requirement §E-6: Credentials never appear in serialized responses.
Requirement §E-2: A normal user cannot register providers.
"""
from __future__ import annotations

import json

from django.test import TestCase
from django.urls import reverse

from whatsapp.models import WhatsAppAccount
from .helpers import make_meta_account, make_gateway_account, make_user

# Sentinel values stored in test accounts (encrypted at rest, must NOT appear in API output)
_FAKE_TOKEN  = "FAKE_SECRET_TOKEN_MUST_NOT_APPEAR"
_FAKE_SECRET = "FAKE_APP_SECRET_MUST_NOT_APPEAR"
_FAKE_APIKEY = "FAKE_GATEWAY_KEY_MUST_NOT_APPEAR"


class CredentialNeverExposedTests(TestCase):
    """Every hub API endpoint must never reveal credential values."""

    def setUp(self):
        self.user = make_user("cred_test_user")
        self.acc  = make_meta_account(self.user, phone="9190000000040")
        # Store detectable sentinel values
        self.acc.meta_access_token = _FAKE_TOKEN
        self.acc.meta_app_secret   = _FAKE_SECRET
        self.acc.save(update_fields=["meta_access_token", "meta_app_secret"])
        self.client.force_login(self.user)

    def _assert_no_credentials(self, response_body: str):
        """Assert that no credential sentinel values appear anywhere in the response."""
        self.assertNotIn(_FAKE_TOKEN,  response_body, "Access token must NOT appear in API response")
        self.assertNotIn(_FAKE_SECRET, response_body, "App secret must NOT appear in API response")
        self.assertNotIn(_FAKE_APIKEY, response_body, "API key must NOT appear in API response")
        # Also assert none of the known field names are in the response
        sensitive_fields = [
            "meta_access_token", "meta_app_secret", "gateway_api_key",
            "webhook_secret", "meta_verify_token",
        ]
        for field in sensitive_fields:
            self.assertNotIn(field, response_body,
                             f"Sensitive field name '{field}' must not appear in API response")

    def test_configs_list_no_credentials(self):
        url  = reverse("hub-configs-list")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self._assert_no_credentials(resp.content.decode())

    def test_config_status_no_credentials(self):
        url  = reverse("hub-config-status", kwargs={"account_id": self.acc.id})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self._assert_no_credentials(resp.content.decode())

    def test_capabilities_no_credentials(self):
        url  = reverse("hub-config-capabilities", kwargs={"account_id": self.acc.id})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self._assert_no_credentials(resp.content.decode())

    def test_test_config_no_credentials(self):
        url  = reverse("hub-config-test", kwargs={"account_id": self.acc.id})
        resp = self.client.post(url)
        self._assert_no_credentials(resp.content.decode())

    def test_activate_response_no_credentials(self):
        url  = reverse("hub-config-activate", kwargs={"account_id": self.acc.id})
        resp = self.client.post(url, data={"dry_run": "true"}, content_type="application/json")
        self._assert_no_credentials(resp.content.decode())

    def test_audit_log_no_credentials(self):
        url  = reverse("hub-audit-log")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self._assert_no_credentials(resp.content.decode())

    def test_gateway_account_no_credentials(self):
        gw = make_gateway_account(self.user, phone="9190000000041")
        gw.gateway_api_key = _FAKE_APIKEY
        gw.save(update_fields=["gateway_api_key"])

        url  = reverse("hub-configs-list")
        resp = self.client.get(url)
        self._assert_no_credentials(resp.content.decode())


class NormalUserCannotRegisterProvidersTests(TestCase):
    """
    Requirement §E-2:
    Provider registration is a code-level operation — not available via any API.
    Normal users must not be able to register providers through the API.
    """

    def setUp(self):
        self.user = make_user("normal_user")
        self.client.force_login(self.user)

    def test_no_provider_registration_endpoint_exists(self):
        """
        There must be no HTTP endpoint that accepts a provider class FQN
        and registers it. Verify that the providers-list endpoint is GET-only.
        """
        url = reverse("hub-providers-list")
        resp = self.client.post(url, data={"provider_class": "whatsapp.hub.adapters.meta_cloud_adapter.MetaCloudAdapter"})
        # Must be 405 Method Not Allowed (GET-only endpoint)
        self.assertEqual(resp.status_code, 405)

    def test_registry_only_accepts_allowlisted_classes(self):
        """
        Calling register_adapter with a non-allowlisted class must raise ValueError,
        regardless of who calls it.
        """
        from whatsapp.hub.base import WhatsAppProviderAdapter, AdapterResult, ConnectionStatus, ProviderCapability
        from whatsapp.hub.registry import register_adapter

        class MaliciousAdapter(WhatsAppProviderAdapter):
            provider_key = "malicious"
            display_name = "Evil Provider"
            capabilities = frozenset()
            def validate_configuration(self): return AdapterResult(ok=True, status_code=200, response_text="", provider="malicious")
            def connect(self): return AdapterResult(ok=True, status_code=200, response_text="", provider="malicious")
            def disconnect(self): return AdapterResult(ok=True, status_code=200, response_text="", provider="malicious")
            def get_connection_status(self): return ConnectionStatus(connected=False, status_label="disconnected")
            def health_check(self): return AdapterResult(ok=True, status_code=200, response_text="", provider="malicious")
            def send_text(self, *, to, text, **k): return AdapterResult(ok=True, status_code=200, response_text="", provider="malicious")
            def process_incoming_webhook(self, *, raw_body, headers): return []
            def normalize_delivery_status(self, *, raw_status): return "unknown"

        with self.assertRaises(ValueError, msg="Non-allowlisted adapter must raise ValueError"):
            register_adapter(MaliciousAdapter)

    def test_registry_is_not_editable_via_api(self):
        """Providers list is read-only; no write operations are exposed via HTTP."""
        url = reverse("hub-providers-list")
        for method in [self.client.put, self.client.patch, self.client.delete]:
            resp = method(url)
            self.assertIn(resp.status_code, [405, 403, 404])
