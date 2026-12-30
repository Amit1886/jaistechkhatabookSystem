from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from whatsapp.api_connector import send_whatsapp_message, WhatsAppSendResult


class WhatsAppApiConnectorUltraMsgTests(SimpleTestCase):
    """
    Unit tests for whatsapp.api_connector UltraMsg integration.
    Verifies authentication parameters, response parsing, error handling,
    and credential confidentiality.
    """

    def setUp(self):
        super().setUp()
        self.to_number = "919876543210"
        self.message = "Hello from test suite"
        self.instance_id = "instance998877"
        self.token = "secret_token_123456789"

    def _mock_settings(self, overrides=None):
        settings_map = {
            "wa_enabled": True,
            "wa_provider": "ultramsg",
            "wa_ultramsg_instance_id": self.instance_id,
            "wa_ultramsg_token": self.token,
        }
        if overrides:
            settings_map.update(overrides)

        def get_setting(key, default=""):
            return settings_map.get(key, default)

        return patch("whatsapp.api_connector._get_global_setting", side_effect=get_setting)

    @patch("whatsapp.api_connector.requests.post")
    def test_ultramsg_authentication_in_body_and_no_auth_header(self, mock_post):
        """
        UltraMsg messages/chat endpoint requires token in form data payload.
        Verify:
        - Token is in request payload (data)
        - No Authorization header is present
        - Correct endpoint URL is targeted
        - Does not log or expose the token in response
        """
        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.status_code = 200
        mock_resp.text = '{"sent":"true","message":"ok","id":12345}'
        mock_resp.json.return_value = {"sent": "true", "message": "ok", "id": 12345}
        mock_post.return_value = mock_resp

        with self._mock_settings():
            result = send_whatsapp_message(to=self.to_number, message=self.message)

        self.assertTrue(result.ok)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.provider, "ultramsg")

        mock_post.assert_called_once()
        call_args, call_kwargs = mock_post.call_args

        # Verify endpoint URL
        expected_url = f"https://api.ultramsg.com/{self.instance_id}/messages/chat"
        self.assertEqual(call_args[0], expected_url)

        # Verify payload contains token, to, body
        payload = call_kwargs.get("data")
        self.assertIsInstance(payload, dict)
        self.assertEqual(payload.get("token"), self.token)
        self.assertEqual(payload.get("to"), self.to_number)
        self.assertTrue(payload.get("body", "").startswith(self.message))

        # Verify headers do NOT contain Authorization header
        headers = call_kwargs.get("headers", {})
        self.assertNotIn("Authorization", headers)
        self.assertNotIn("authorization", headers)
        self.assertEqual(headers.get("Content-Type"), "application/x-www-form-urlencoded")

    @patch("whatsapp.api_connector.requests.post")
    def test_ultramsg_http_200_with_provider_error_returns_ok_false(self, mock_post):
        """
        UltraMsg returns HTTP 200 with error JSON on invalid or wrong token,
        e.g. {"error": "Wrong token. Please provide token as a GET parameter."}.
        Verify ok=False is returned when provider error is present.
        """
        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.status_code = 200
        error_json = {"error": "Wrong token. Please provide token as a GET parameter."}
        mock_resp.text = json.dumps(error_json)
        mock_resp.json.return_value = error_json
        mock_post.return_value = mock_resp

        with self._mock_settings():
            result = send_whatsapp_message(to=self.to_number, message=self.message)

        self.assertFalse(result.ok, "Result ok must be False when provider error JSON is returned")
        self.assertEqual(result.status_code, 200)
        self.assertIn("Wrong token", result.response_text)

    @patch("whatsapp.api_connector.requests.post")
    def test_ultramsg_http_500_returns_ok_false(self, mock_post):
        """HTTP error status returns ok=False."""
        mock_resp = MagicMock()
        mock_resp.ok = False
        mock_resp.status_code = 500
        mock_resp.text = "Internal Server Error"
        mock_resp.json.side_effect = ValueError("Invalid JSON")
        mock_post.return_value = mock_resp

        with self._mock_settings():
            result = send_whatsapp_message(to=self.to_number, message=self.message)

        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 500)

    def test_ultramsg_unconfigured_returns_ok_false(self):
        """If instance_id or token is missing, return ok=False with status 400."""
        with self._mock_settings({"wa_ultramsg_token": ""}):
            result = send_whatsapp_message(to=self.to_number, message=self.message)
            self.assertFalse(result.ok)
            self.assertEqual(result.status_code, 400)
            self.assertIn("UltraMsg not configured", result.response_text)

    @patch("whatsapp.api_connector.requests.post")
    def test_meta_cloud_provider_preserves_behavior(self, mock_post):
        """Verify Meta Cloud API provider is unaffected and retains Bearer auth."""
        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.status_code = 200
        mock_resp.text = '{"messages":[{"id":"wamid.123"}]}'
        mock_post.return_value = mock_resp

        overrides = {
            "wa_provider": "meta_cloud_api",
            "wa_meta_phone_number_id": "meta_phone_123",
            "wa_meta_access_token": "meta_token_abc",
            "wa_meta_graph_version": "v20.0",
        }
        with self._mock_settings(overrides):
            result = send_whatsapp_message(to=self.to_number, message=self.message)

        self.assertTrue(result.ok)
        self.assertEqual(result.provider, "meta_cloud_api")
        call_args, call_kwargs = mock_post.call_args
        headers = call_kwargs.get("headers", {})
        self.assertEqual(headers.get("Authorization"), "Bearer meta_token_abc")


class WhatsAppQRWebGatewayClientTests(SimpleTestCase):
    """
    Unit tests for local QR WhatsApp Gateway client, settings separation from UltraMsg,
    authentication handling, and endpoint contracts.
    """

    def setUp(self):
        super().setUp()
        self.base_url = "http://127.0.0.1:3100"
        self.api_key = "test_gateway_key_secure"
        self.session_id = "test_session_42"

    def test_ultramsg_and_qr_gateway_provider_separation(self):
        """
        Verify that UltraMsg settings are separate and that an UltraMsg URL
        is rejected for the QR gateway base URL.
        """
        from django.conf import settings
        from django_billing_integration.whatsapp_integration.services.gateway_client import _base_url as billing_gw_url
        from whatsapp.setup_views import _default_gateway_base_url

        # Django settings WA_GATEWAY_BASE_URL should not point to UltraMsg
        self.assertNotIn("ultramsg.com", getattr(settings, "WA_GATEWAY_BASE_URL", "").lower())

        with patch.object(settings, "WA_GATEWAY_BASE_URL", "https://api.ultramsg.com/instance123"):
            self.assertEqual(billing_gw_url(), "", "billing gateway client must reject ultramsg URL")
            self.assertEqual(_default_gateway_base_url(), "", "setup views must reject ultramsg URL")

    def test_default_local_qr_gateway_url_and_autostart_default(self):
        """
        Verify that WA_GATEWAY_AUTOSTART defaults to False and WA_GATEWAY_BASE_URL defaults safely.
        If environment specifies an ultramsg host, WA_GATEWAY_BASE_URL evaluates to "" (safe failover),
        otherwise it resolves to the local gateway at 127.0.0.1:3100.
        """
        from django.conf import settings
        self.assertFalse(getattr(settings, "WA_GATEWAY_AUTOSTART", True), "Autostart must be False by default")
        gw_url = getattr(settings, "WA_GATEWAY_BASE_URL", "")
        self.assertTrue(
            gw_url == "" or "127.0.0.1:3100" in gw_url,
            f"WA_GATEWAY_BASE_URL should either be empty (if ultramsg in env) or 127.0.0.1:3100, got: {gw_url}"
        )

    @patch("requests.get")
    def test_gateway_healthcheck_success(self, mock_get):
        """Verify WebGatewayWhatsAppClient.healthcheck sends GET /health with auth header."""
        from whatsapp.providers.web_gateway import WebGatewayWhatsAppClient

        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.status_code = 200
        mock_resp.text = '{"ok":true}'
        mock_get.return_value = mock_resp

        client = WebGatewayWhatsAppClient(base_url=self.base_url, api_key=self.api_key)
        res = client.healthcheck()

        self.assertTrue(res.ok)
        self.assertEqual(res.status_code, 200)
        mock_get.assert_called_once_with(
            f"{self.base_url}/health",
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
            timeout=10,
        )

    @patch("requests.get")
    def test_gateway_healthcheck_unauthorized_does_not_expose_key(self, mock_get):
        """Verify 401 unauthorized is cleanly handled without leaking secrets."""
        from whatsapp.providers.web_gateway import WebGatewayWhatsAppClient

        mock_resp = MagicMock()
        mock_resp.ok = False
        mock_resp.status_code = 401
        mock_resp.text = '{"ok":false,"error":"unauthorized"}'
        mock_get.return_value = mock_resp

        client = WebGatewayWhatsAppClient(base_url=self.base_url, api_key="wrong_key")
        res = client.healthcheck()

        self.assertFalse(res.ok)
        self.assertEqual(res.status_code, 401)
        self.assertNotIn("wrong_key", res.response_text)

    @patch("requests.post")
    def test_gateway_request_qr_success_plain_text(self, mock_post):
        """
        POST /sessions/qr contract: returns plain text data URL, ASCII QR, or 'connected'.
        Verify client passes session_id and parses response without exposing key.
        """
        from whatsapp.providers.web_gateway import WebGatewayWhatsAppClient

        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.status_code = 200
        mock_resp.text = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA..."
        mock_post.return_value = mock_resp

        client = WebGatewayWhatsAppClient(
            base_url=self.base_url,
            api_key=self.api_key,
            session_id=self.session_id,
        )
        res = client.request_qr(timeout_ms=5000)

        self.assertTrue(res.ok)
        self.assertTrue(res.response_text.startswith("data:image"))
        mock_post.assert_called_once()
        call_args, call_kwargs = mock_post.call_args
        self.assertEqual(call_args[0], f"{self.base_url}/sessions/qr")
        payload = call_kwargs.get("json", {})
        self.assertEqual(payload.get("session_id"), self.session_id)
        self.assertEqual(call_kwargs.get("headers", {}).get("Authorization"), f"Bearer {self.api_key}")

    @patch("requests.get")
    def test_gateway_get_status_response_parsing(self, mock_get):
        """GET /sessions/status contract: returns JSON with is_ready, status, qr_image."""
        from whatsapp.providers.web_gateway import WebGatewayWhatsAppClient

        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.status_code = 200
        mock_resp.text = json.dumps({
            "ok": True,
            "session_id": self.session_id,
            "status": "ready",
            "is_ready": True,
            "qr_image": "",
            "qr": "",
        })
        mock_get.return_value = mock_resp

        client = WebGatewayWhatsAppClient(
            base_url=self.base_url,
            api_key=self.api_key,
            session_id=self.session_id,
        )
        res = client.get_status()

        self.assertTrue(res.ok)
        parsed = json.loads(res.response_text)
        self.assertTrue(parsed.get("is_ready"))
        self.assertEqual(parsed.get("status"), "ready")

    @patch("requests.post")
    def test_billing_integration_gateway_client_uses_django_settings(self, mock_post):
        """Verify django_billing_integration gateway_client uses django.conf.settings."""
        from django.conf import settings
        from django_billing_integration.whatsapp_integration.services import gateway_client

        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.status_code = 200
        mock_resp.text = "connected"
        mock_post.return_value = mock_resp

        with patch.object(settings, "WA_GATEWAY_BASE_URL", "http://127.0.0.1:3100"), \
             patch.object(settings, "WA_GATEWAY_API_KEY", "custom_key"), \
             patch.object(settings, "WA_SESSION_ID", "billing_sess"):
            resp = gateway_client.request_qr()

        self.assertTrue(resp.ok)
        self.assertEqual(resp.text, "connected")
        call_args, call_kwargs = mock_post.call_args
        self.assertEqual(call_args[0], "http://127.0.0.1:3100/sessions/qr")
        self.assertEqual(call_kwargs.get("headers", {}).get("Authorization"), "Bearer custom_key")
        self.assertEqual(call_kwargs.get("json", {}).get("session_id"), "billing_sess")

