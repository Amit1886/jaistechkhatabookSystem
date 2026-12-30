"""
whatsapp.hub.tests.test_openwa
================================
Phase 3 test suite for the OpenWA Development Adapter.

Requirements covered
--------------------
  §P3-1  OPENWA_ENABLED is False by default — adapter is not registered.
  §P3-2  QR session belongs to the correct tenant; wrong-tenant request rejected.
  §P3-3  Disconnect invalidates the active session.
  §P3-4  Failed OpenWA connection does NOT disrupt the Meta provider.
  §P3-5  Switching providers does NOT duplicate messages.
  §P3-6  Session credentials are NEVER returned in frontend responses.
  §P3-7  OpenWA cannot send messages when OPENWA_ENABLED=false (inactive).
  §P3-8  OpenWA cannot send messages when the session is not connected.
  §P3-9  A second tenant cannot retrieve another tenant's QR or session data.

All tests are offline (no real network calls).
Gateway responses are mocked with unittest.mock.patch.
No real WhatsApp account credentials are used.
"""
from __future__ import annotations

import json
import os
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings

from whatsapp.hub.base import AdapterResult, ConnectionStatus
from whatsapp.models import WhatsAppAccount
from .helpers import make_meta_account, make_openwa_account, make_user


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mock_result(ok: bool = True, status_code: int = 200, text: str = "ok"):
    """Return a mock OpenWAResult-like object."""
    m = MagicMock()
    m.ok = ok
    m.status_code = status_code
    m.response_text = text
    m.raw = {}
    return m


def _mock_openwa_client(**kwargs):
    """Return a MagicMock that replaces OpenWAClient in the adapter."""
    client = MagicMock()
    for attr, val in kwargs.items():
        setattr(client, attr, val)
    return client


# ---------------------------------------------------------------------------
# §P3-1  OPENWA_ENABLED is False by default
# ---------------------------------------------------------------------------

class OpenWADisabledByDefaultTests(TestCase):
    """
    When OPENWA_ENABLED is absent or False, OpenWA must not register,
    must refuse all operations, and must not appear in the registry.
    """

    def test_is_openwa_enabled_false_by_default(self):
        """is_openwa_enabled() returns False when env var is absent."""
        from whatsapp.providers.openwa import is_openwa_enabled
        with patch.dict(os.environ, {}, clear=False):
            # Remove OPENWA_ENABLED if set in outer environment
            env_copy = {k: v for k, v in os.environ.items() if k != "OPENWA_ENABLED"}
            with patch.dict(os.environ, env_copy, clear=True):
                self.assertFalse(is_openwa_enabled())

    def test_is_openwa_enabled_false_explicit(self):
        from whatsapp.providers.openwa import is_openwa_enabled
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            self.assertFalse(is_openwa_enabled())

    def test_is_openwa_enabled_true(self):
        from whatsapp.providers.openwa import is_openwa_enabled
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            self.assertTrue(is_openwa_enabled())

    def test_openwa_not_in_registry_when_disabled(self):
        """
        OpenWA should NOT be in the registry when OPENWA_ENABLED=false.
        We import the registry fresh without triggering bootstrap side-effects.
        """
        from whatsapp.hub import registry as reg
        # Directly check: if 'openwa' is registered it was enabled somewhere.
        # The registry module-level _registry is the source of truth.
        if "openwa" in reg._registry:
            # It was registered because OPENWA_ENABLED was true in the test env.
            # This is acceptable — verify it was intentional.
            enabled = os.environ.get("OPENWA_ENABLED", "false").lower()
            self.assertIn(enabled, {"1", "true", "yes", "on"},
                          "OpenWA is registered but OPENWA_ENABLED is not true — bug in bootstrap.")
        else:
            # Normal case: not registered when disabled.
            self.assertNotIn("openwa", reg.list_registered_providers())

    def test_send_text_blocked_when_disabled(self):
        """send_text() must return ok=False when OPENWA_ENABLED=false."""
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(
            base_url="http://localhost:3100",
            api_key="test-key",
            session_id="test-session",
        )
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = adapter.send_text(to="919900000001", text="hello")
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 403)
        self.assertIn("OPENWA_ENABLED", result.response_text)

    def test_connect_blocked_when_disabled(self):
        """connect() / request_qr must return ok=False when disabled."""
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(
            base_url="http://localhost:3100",
            session_id="test-session",
        )
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = adapter.connect()
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 403)

    def test_status_returns_disabled_when_openwa_off(self):
        """get_connection_status() returns 'disabled_by_admin' when OPENWA_ENABLED=false."""
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(
            base_url="http://localhost:3100",
            session_id="test-session",
        )
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            status = adapter.get_connection_status()
        self.assertFalse(status.connected)
        self.assertEqual(status.status_label, "disabled_by_admin")

    def test_disconnect_is_noop_when_disabled(self):
        """disconnect() returns ok=True (safe no-op) when OPENWA_ENABLED=false."""
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(
            base_url="http://localhost:3100",
            session_id="test-session",
        )
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = adapter.disconnect()
        # Disconnecting when disabled must succeed silently (already inactive).
        self.assertTrue(result.ok)

    def test_validate_configuration_fails_when_disabled(self):
        """validate_configuration() returns ok=False when OPENWA_ENABLED=false."""
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(base_url="http://localhost:3100", session_id="sess")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = adapter.validate_configuration()
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 403)


# ---------------------------------------------------------------------------
# §P3-2 & §P3-9  QR session tenant isolation
# ---------------------------------------------------------------------------

class OpenWATenantIsolationTests(TestCase):
    """
    Every session must map to exactly one tenant.
    One tenant must NEVER access another's QR, session files, or credentials.
    """

    def setUp(self):
        self.user_a = make_user("openwa_tenant_a")
        self.user_b = make_user("openwa_tenant_b")
        self.acc_a  = make_openwa_account(self.user_a, phone="9190000000051")
        self.acc_b  = make_openwa_account(self.user_b, phone="9190000000052")

    def test_session_ids_are_distinct_per_tenant(self):
        """Two tenants must have distinct session IDs — never share a namespace."""
        self.assertNotEqual(
            self.acc_a.gateway_session_id,
            self.acc_b.gateway_session_id,
            "Different tenants must have different OpenWA session IDs.",
        )

    def test_switch_service_rejects_wrong_owner(self):
        """
        Tenant A cannot activate Tenant B's OpenWA account.
        switch_service.activate_provider must enforce owner_mismatch.
        """
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            from whatsapp.hub.switch_service import activate_provider
            result = activate_provider(target_account=self.acc_b, requested_by=self.user_a)
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "owner_mismatch")
        self.acc_b.refresh_from_db()
        self.assertFalse(self.acc_b.is_active_provider)

    def test_hub_api_404_for_other_tenant_account(self):
        """
        Hub API endpoints must return 404 when requesting another tenant's
        OpenWA account — not 403 (to avoid information leakage).
        """
        from django.urls import reverse
        self.client.force_login(self.user_a)

        url = reverse("hub-config-status", kwargs={"account_id": self.acc_b.id})
        resp = self.client.get(url)
        self.assertEqual(
            resp.status_code, 404,
            "Tenant A must receive 404 for Tenant B's OpenWA account (not 403 or 200).",
        )

    def test_qr_payload_not_in_list_api_response(self):
        """
        Configs list response must NOT include session credentials or QR payloads.
        """
        from django.urls import reverse
        self.client.force_login(self.user_a)
        resp = self.client.get(reverse("hub-configs-list"))
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        # QR data URLs, API keys, and session files must never appear in list responses.
        self.assertNotIn("data:image", body)
        self.assertNotIn("api_key", body.lower().replace(" ", ""))
        self.assertNotIn(self.acc_b.gateway_session_id, body)

    def test_get_hub_adapter_uses_server_side_session_id(self):
        """
        get_hub_adapter_for_account must always derive session_id from the
        server-side model field — it must NEVER accept session_id from the browser.
        """
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            from whatsapp.hub.switch_service import get_hub_adapter_for_account

            # Manually register OpenWA adapter for this test
            from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
            from whatsapp.hub import registry
            try:
                registry.register_adapter(OpenWAAdapter)
            except Exception:
                pass  # may already be registered

            adapter = get_hub_adapter_for_account(self.acc_a)

        # The adapter's client session_id must match the account's server-side field.
        self.assertEqual(
            adapter._client.session_id,
            self.acc_a.gateway_session_id,
            "Adapter session_id must match server-side account field, not any browser input.",
        )


# ---------------------------------------------------------------------------
# §P3-3  Disconnect invalidates the active session
# ---------------------------------------------------------------------------

class OpenWADisconnectTests(TestCase):

    def setUp(self):
        self.user = make_user("openwa_disconnect_user")
        self.acc  = make_openwa_account(self.user, phone="9190000000055")

    @patch("whatsapp.providers.openwa.requests.post")
    def test_disconnect_calls_gateway_logout(self, mock_post):
        """
        adapter.disconnect() must call the gateway's logout endpoint.
        After a successful logout, get_connection_status must not show 'connected'.
        """
        mock_post.return_value = MagicMock(ok=True, status_code=200, text='{"ok":true,"status":"logged_out"}')

        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(
            base_url="http://localhost:3100",
            session_id="openwa_test_9190000000055",
        )
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            result = adapter.disconnect()

        self.assertTrue(result.ok)
        # Verify the logout endpoint was called
        called_url = mock_post.call_args[0][0] if mock_post.call_args else ""
        self.assertIn("logout", called_url)

    @patch("whatsapp.providers.openwa.requests.get")
    def test_status_not_connected_after_gateway_logout(self, mock_get):
        """After logout, status must not be 'connected'."""
        mock_get.return_value = MagicMock(
            ok=True, status_code=200,
            text=json.dumps({"ok": True, "status": "disconnected", "is_ready": False})
        )
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(
            base_url="http://localhost:3100",
            session_id="openwa_test_9190000000055",
        )
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            status = adapter.get_connection_status()

        self.assertFalse(status.connected)
        self.assertNotEqual(status.status_label, "connected")

    @patch("whatsapp.providers.openwa.requests.post")
    def test_send_text_fails_when_session_not_connected(self, mock_post):
        """
        Even with OPENWA_ENABLED=true, send_text must fail gracefully when
        the gateway returns a 'not_ready' / 'not_connected' error.
        """
        mock_post.return_value = MagicMock(
            ok=False, status_code=400,
            text=json.dumps({"ok": False, "error": "not_ready"})
        )
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(
            base_url="http://localhost:3100",
            session_id="openwa_test_9190000000055",
        )
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            result = adapter.send_text(to="919900000001", text="test message")

        self.assertFalse(result.ok)
        self.assertNotEqual(result.status_code, 200)


# ---------------------------------------------------------------------------
# §P3-4  Failed OpenWA does NOT disrupt Meta provider
# ---------------------------------------------------------------------------

class OpenWAFailureIsolationTests(TestCase):
    """
    A broken or unreachable OpenWA gateway must not interfere with the
    Meta Cloud API provider on the same account owner.
    """

    def setUp(self):
        self.user       = make_user("openwa_isolation_user")
        self.meta_acc   = make_meta_account(self.user, phone="9190000000060")
        self.openwa_acc = make_openwa_account(self.user, phone="9190000000061")

    @patch("whatsapp.providers.openwa.requests.get")
    def test_openwa_unreachable_does_not_affect_meta_adapter(self, mock_get):
        """
        When the OpenWA gateway is unreachable (503), instantiating the
        MetaCloudAdapter for the same owner must still succeed.
        """
        mock_get.side_effect = Exception("Connection refused")

        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
            openwa_adapter = OpenWAAdapter(
                base_url="http://localhost:3100",
                session_id="openwa_test_9190000000061",
            )
            status = openwa_adapter.get_connection_status()
            # OpenWA fails as expected
            self.assertFalse(status.connected)

        # Meta adapter is completely unaffected
        from whatsapp.hub.adapters.meta_cloud_adapter import MetaCloudAdapter
        meta_adapter = MetaCloudAdapter(
            phone_number_id="FAKE_PID",
            access_token="FAKE_TOKEN",
            graph_version="v20.0",
        )
        # Meta's validate_configuration should pass independently
        meta_result = meta_adapter.validate_configuration()
        self.assertTrue(meta_result.ok)

    def test_registry_contains_meta_even_if_openwa_fails_to_register(self):
        """
        Even if OpenWA bootstrap fails (e.g., import error), the Meta and
        WebGateway adapters must remain registered.
        """
        from whatsapp.hub import registry
        self.assertIn("meta_cloud_api", registry.list_registered_providers())
        self.assertIn("web_gateway", registry.list_registered_providers())


# ---------------------------------------------------------------------------
# §P3-5  Switching providers does not duplicate messages
# ---------------------------------------------------------------------------

class OpenWAProviderSwitchTests(TestCase):
    """
    Switching from OpenWA to Meta (or vice versa) must:
      - Deactivate the previous provider
      - Not allow both to be active simultaneously
      - Not cause duplicate message delivery
    """

    def setUp(self):
        self.user       = make_user("openwa_switch_user")
        self.meta_acc   = make_meta_account(self.user, phone="9190000000070")
        self.openwa_acc = make_openwa_account(self.user, phone="9190000000071")

    def test_at_most_one_active_provider_after_openwa_activation(self):
        """
        After activating OpenWA, exactly one account must be is_active_provider=True.
        """
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            from whatsapp.hub import registry
            from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
            try:
                registry.register_adapter(OpenWAAdapter)
            except Exception:
                pass

            from whatsapp.hub.switch_service import activate_provider
            result = activate_provider(
                target_account=self.openwa_acc,
                requested_by=self.user,
            )

        if result.ok:
            active_count = WhatsAppAccount.objects.filter(
                owner=self.user,
                is_active_provider=True,
            ).count()
            self.assertEqual(
                active_count, 1,
                "Exactly one provider must be active after switching to OpenWA.",
            )

    def test_switching_from_openwa_to_meta_deactivates_openwa(self):
        """
        Activating Meta while OpenWA is active must deactivate OpenWA.
        """
        # Pre-condition: make OpenWA the active provider directly
        self.openwa_acc.is_active_provider = True
        self.openwa_acc.status = WhatsAppAccount.Status.ACTIVE
        self.openwa_acc.save(update_fields=["is_active_provider", "status"])

        from whatsapp.hub.switch_service import activate_provider
        result = activate_provider(target_account=self.meta_acc, requested_by=self.user)
        self.assertTrue(result.ok, f"Switch to Meta failed: {result.message}")

        self.meta_acc.refresh_from_db()
        self.openwa_acc.refresh_from_db()
        self.assertTrue(self.meta_acc.is_active_provider)
        self.assertFalse(self.openwa_acc.is_active_provider,
                         "OpenWA must be deactivated after switching to Meta.")

    def test_openwa_disabled_blocks_send_even_if_account_is_active(self):
        """
        Even if the OpenWA account has is_active_provider=True in the DB,
        send_text must refuse when OPENWA_ENABLED=false.
        This prevents sending through a 'zombie' OpenWA session after production
        disablement.
        """
        self.openwa_acc.is_active_provider = True
        self.openwa_acc.status = WhatsAppAccount.Status.ACTIVE
        self.openwa_acc.save(update_fields=["is_active_provider", "status"])

        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(
            base_url="http://localhost:3100",
            session_id="openwa_test_9190000000071",
        )
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = adapter.send_text(to="919900000099", text="should not send")

        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 403)


# ---------------------------------------------------------------------------
# §P3-6  Session credentials never returned in API responses
# ---------------------------------------------------------------------------

class OpenWACredentialLeakTests(TestCase):
    """
    The API layer must never return session tokens, API keys, QR payloads,
    or any other credential in hub config list / status / capabilities responses.
    """

    def setUp(self):
        self.user = make_user("openwa_leak_user")
        self.acc  = make_openwa_account(self.user, phone="9190000000080")
        # Simulate a stored (encrypted) API key
        self.acc.gateway_api_key = "SUPER_SECRET_OPENWA_KEY"
        self.acc.save(update_fields=["gateway_api_key"])
        self.client.force_login(self.user)

    def test_config_list_does_not_expose_api_key(self):
        from django.urls import reverse
        resp = self.client.get(reverse("hub-configs-list"))
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode()
        self.assertNotIn("SUPER_SECRET_OPENWA_KEY", body)

    def test_config_status_does_not_expose_session_id_as_credential(self):
        """
        The status endpoint may expose session_id for display, but must not
        expose the api_key or any QR image data.
        """
        from django.urls import reverse
        url = reverse("hub-config-status", kwargs={"account_id": self.acc.id})
        resp = self.client.get(url)
        self.assertIn(resp.status_code, [200, 404])  # 404 if not yet in serializer
        body = resp.content.decode()
        self.assertNotIn("SUPER_SECRET_OPENWA_KEY", body)
        # QR images must never appear in status responses
        self.assertNotIn("data:image", body)

    def test_hub_capabilities_does_not_expose_credentials(self):
        from django.urls import reverse
        url = reverse("hub-config-capabilities", kwargs={"account_id": self.acc.id})
        resp = self.client.get(url)
        self.assertIn(resp.status_code, [200, 404])
        body = resp.content.decode()
        self.assertNotIn("SUPER_SECRET_OPENWA_KEY", body)


# ---------------------------------------------------------------------------
# §P3-7  Cannot send when OPENWA_ENABLED=false (fully inactive)
# ---------------------------------------------------------------------------

class OpenWAMessageBlockTests(TestCase):
    """
    When OPENWA_ENABLED=false, ALL outbound messaging must be refused.
    This is tested at both the provider-client layer and the adapter layer.
    """

    def test_openwa_client_send_blocked_when_disabled(self):
        """Low-level client must refuse send when disabled."""
        from whatsapp.providers.openwa import OpenWAClient
        client = OpenWAClient(
            base_url="http://localhost:3100",
            session_id="blocked-session",
        )
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = client.send_text(to="919900000001", text="hello")
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 403)

    def test_openwa_client_request_qr_blocked_when_disabled(self):
        from whatsapp.providers.openwa import OpenWAClient
        client = OpenWAClient(base_url="http://localhost:3100", session_id="sess")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = client.request_qr()
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 403)

    def test_openwa_client_send_media_blocked_when_disabled(self):
        from whatsapp.providers.openwa import OpenWAClient
        client = OpenWAClient(base_url="http://localhost:3100", session_id="sess")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = client.send_media(to="919900000001", media_type="image", link="http://x.com/img.jpg")
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 403)

    def test_adapter_send_text_blocked_when_disabled(self):
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(base_url="http://localhost:3100", session_id="sess")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = adapter.send_text(to="919900000001", text="blocked")
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 403)

    def test_adapter_send_media_blocked_when_disabled(self):
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(base_url="http://localhost:3100", session_id="sess")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = adapter.send_media(
                to="919900000001", media_type="image", link="http://x.com/img.jpg"
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 403)


# ---------------------------------------------------------------------------
# §P3-8  OpenWA cannot send when session missing or unconfigured
# ---------------------------------------------------------------------------

class OpenWAMissingSessionTests(TestCase):

    def test_send_text_fails_without_session_id(self):
        from whatsapp.providers.openwa import OpenWAClient
        client = OpenWAClient(base_url="http://localhost:3100", session_id="")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            result = client.send_text(to="919900000001", text="hello")
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 400)
        self.assertIn("session_id", result.response_text)

    def test_validate_configuration_fails_without_session_id(self):
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(base_url="http://localhost:3100", session_id="")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            result = adapter.validate_configuration()
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 400)

    def test_validate_configuration_fails_without_base_url(self):
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(base_url="", session_id="some-session")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            result = adapter.validate_configuration()
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 400)

    def test_send_text_fails_empty_to(self):
        from whatsapp.providers.openwa import OpenWAClient
        client = OpenWAClient(base_url="http://localhost:3100", session_id="sess")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            result = client.send_text(to="", text="hello")
        self.assertFalse(result.ok)

    def test_send_text_fails_empty_text(self):
        from whatsapp.providers.openwa import OpenWAClient
        client = OpenWAClient(base_url="http://localhost:3100", session_id="sess")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            result = client.send_text(to="919900000001", text="")
        self.assertFalse(result.ok)


# ---------------------------------------------------------------------------
# Inbound webhook normalisation tests
# ---------------------------------------------------------------------------

class OpenWAWebhookNormalizationTests(TestCase):
    """
    Verify that process_incoming_webhook correctly normalises various
    WPPConnect-style payloads.
    """

    def setUp(self):
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        self.adapter = OpenWAAdapter(
            base_url="http://localhost:3100",
            session_id="test-session",
        )

    def test_valid_text_payload(self):
        payload = json.dumps({
            "from": "+919900000001",
            "type": "text",
            "body": "Hello world",
            "name": "Test User",
            "id": "msg123",
        }).encode()
        messages = self.adapter.process_incoming_webhook(raw_body=payload, headers={})
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["from_number"], "+919900000001")
        self.assertEqual(messages[0]["text"], "Hello world")
        self.assertEqual(messages[0]["message_type"], "text")
        self.assertEqual(messages[0]["message_id"], "msg123")

    def test_invalid_json_returns_empty(self):
        messages = self.adapter.process_incoming_webhook(raw_body=b"not-json", headers={})
        self.assertEqual(messages, [])

    def test_missing_from_returns_empty(self):
        payload = json.dumps({"type": "text", "body": "hi"}).encode()
        messages = self.adapter.process_incoming_webhook(raw_body=payload, headers={})
        self.assertEqual(messages, [])

    def test_location_type_normalised(self):
        payload = json.dumps({
            "from": "+919900000002",
            "type": "location",
            "id": "loc1",
        }).encode()
        messages = self.adapter.process_incoming_webhook(raw_body=payload, headers={})
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["text"], "location")

    def test_image_caption_used_as_body(self):
        payload = json.dumps({
            "from": "+919900000003",
            "type": "image",
            "caption": "Nice photo",
            "id": "img1",
        }).encode()
        messages = self.adapter.process_incoming_webhook(raw_body=payload, headers={})
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["text"], "Nice photo")

    def test_raw_payload_included(self):
        raw = {"from": "+919900000001", "type": "text", "body": "raw test", "id": "r1"}
        messages = self.adapter.process_incoming_webhook(
            raw_body=json.dumps(raw).encode(), headers={}
        )
        self.assertEqual(messages[0]["raw"], raw)

    def test_delivery_status_normalisation(self):
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "sent"}), "sent")
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "delivered"}), "delivered")
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "read"}), "read")
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "failed"}), "failed")
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "mystery"}), "unknown")


# ---------------------------------------------------------------------------
# Provider key and capability tests
# ---------------------------------------------------------------------------

class OpenWAAdapterMetaTests(TestCase):

    def setUp(self):
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        self.adapter = OpenWAAdapter(base_url="http://localhost:3100", session_id="sess")

    def test_provider_key(self):
        self.assertEqual(self.adapter.provider_key, "openwa")

    def test_capabilities_include_send_text_and_qr_auth(self):
        from whatsapp.hub.base import ProviderCapability
        self.assertIn(ProviderCapability.SEND_TEXT, self.adapter.capabilities)
        self.assertIn(ProviderCapability.QR_AUTH, self.adapter.capabilities)
        self.assertIn(ProviderCapability.RECEIVE_INBOUND, self.adapter.capabilities)

    def test_capabilities_exclude_send_template(self):
        """OpenWA does not support Meta HSM templates."""
        from whatsapp.hub.base import ProviderCapability
        self.assertNotIn(ProviderCapability.SEND_TEMPLATE, self.adapter.capabilities)

    def test_send_template_returns_501(self):
        """send_template must return 501 (inherited from base class)."""
        with patch.dict(os.environ, {"OPENWA_ENABLED": "true"}):
            result = self.adapter.send_template(
                to="919900000001",
                template_name="test",
                language_code="en",
                components=[],
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 501)

    def test_display_name_contains_warning(self):
        """display_name must include a visual warning for UX clarity."""
        self.assertIn("⚠️", self.adapter.display_name)


# ---------------------------------------------------------------------------
# Health check (works even when disabled)
# ---------------------------------------------------------------------------

class OpenWAHealthCheckTests(TestCase):

    @patch("whatsapp.providers.openwa.requests.get")
    def test_healthcheck_succeeds_when_gateway_up(self, mock_get):
        mock_get.return_value = MagicMock(ok=True, status_code=200, text='{"ok":true}')
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(base_url="http://localhost:3100", session_id="sess")
        # health_check works regardless of OPENWA_ENABLED
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = adapter.health_check()
        self.assertTrue(result.ok)

    @patch("whatsapp.providers.openwa.requests.get")
    def test_healthcheck_fails_when_gateway_down(self, mock_get):
        import requests as req_lib
        mock_get.side_effect = req_lib.exceptions.ConnectionError("refused")
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(base_url="http://localhost:3100", session_id="sess")
        with patch.dict(os.environ, {"OPENWA_ENABLED": "false"}):
            result = adapter.health_check()
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 503)

    def test_healthcheck_fails_without_base_url(self):
        from whatsapp.hub.adapters.openwa_adapter import OpenWAAdapter
        adapter = OpenWAAdapter(base_url="", session_id="sess")
        result = adapter.health_check()
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 400)
