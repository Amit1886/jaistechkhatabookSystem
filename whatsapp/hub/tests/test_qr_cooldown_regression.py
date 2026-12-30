"""
whatsapp.hub.tests.test_qr_cooldown_regression
===============================================
Phase 5 regression tests for the dashboard qr_not_ready bug.

Root cause: the cooldown guard in _request_qr_and_store_session returned
ok=False when the session was disconnected and had no QR image, producing
the false "gateway offline or QR request failed: qr_not_ready" dashboard
error even though the gateway was reachable.

Fix: the cooldown path now only short-circuits when there IS a valid cached
QR or the session is already connected. Disconnected/no-QR sessions fall
through to a fresh request_qr() call.
"""
from __future__ import annotations

import time
import json
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from whatsapp.models import WhatsAppAccount, WhatsAppSession
from whatsapp.hub.tests.helpers import make_user


def _make_account(user, *, url="http://127.0.0.1:3100", phone="919900000099"):
    return WhatsAppAccount.objects.create(
        owner=user,
        label="Regression Test Account",
        phone_number=phone,
        provider=WhatsAppAccount.Provider.WEB_GATEWAY,
        status=WhatsAppAccount.Status.DISCONNECTED,
        gateway_base_url=url,
        gateway_api_key="test-api-key",
        gateway_session_id="testsessionid001",
    )


class QrNotReadyCooldownRegressionTests(TestCase):

    def setUp(self):
        self.user = make_user("qr_regress_user")
        self.client.force_login(self.user)

    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    def test_disconnected_session_bypasses_cooldown_and_gets_fresh_qr(self, mock_qr, mock_status, mock_avail):
        """Disconnected session with no QR must bypass cooldown and call request_qr()."""
        from whatsapp.providers.web_gateway import GatewayResult
        from whatsapp.setup_views import _request_qr_and_store_session, _QR_INIT_COOLDOWN

        acc = _make_account(self.user, phone="919900000001")
        _QR_INIT_COOLDOWN[str(acc.id)] = time.time() - 1.0

        mock_status.return_value = GatewayResult(ok=True, status_code=200,
            response_text='{"status":"disconnected","is_ready":false,"is_logged_in":false,"qr_image":""}')
        mock_qr.return_value = GatewayResult(ok=True, status_code=200,
            response_text="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAUA")

        ok, payload, is_conn = _request_qr_and_store_session(account=acc)

        self.assertTrue(ok, "Must return ok=True when fresh QR is available")
        self.assertFalse(is_conn)
        self.assertTrue(payload.startswith("data:image"), f"Expected QR data URL, got: {payload[:80]}")
        mock_qr.assert_called_once()

        sess = WhatsAppSession.objects.filter(account=acc).first()
        self.assertIsNotNone(sess)
        self.assertEqual(sess.status, WhatsAppSession.Status.QR_REQUIRED)
        self.assertTrue(sess.qr_payload.startswith("data:image"))

    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    def test_cooldown_preserves_active_qr_without_new_request(self, mock_qr, mock_status, mock_avail):
        """Cooldown with active QR must return cached QR without calling request_qr."""
        from whatsapp.providers.web_gateway import GatewayResult
        from whatsapp.setup_views import _request_qr_and_store_session, _QR_INIT_COOLDOWN

        acc = _make_account(self.user, phone="919900000002")
        _QR_INIT_COOLDOWN[str(acc.id)] = time.time() - 1.0
        cached_qr = "data:image/png;base64,CACHEDQRIMAGE=="
        mock_status.return_value = GatewayResult(ok=True, status_code=200,
            response_text=json.dumps({"status":"qr_pending","is_ready":False,"qr_image":cached_qr}))

        ok, payload, is_conn = _request_qr_and_store_session(account=acc)

        self.assertTrue(ok)
        self.assertFalse(is_conn)
        self.assertEqual(payload, cached_qr)
        mock_qr.assert_not_called()

    @patch("whatsapp.setup_views.is_gateway_available", return_value=False)
    def test_gateway_offline_returns_safe_error(self, mock_avail):
        """Unreachable gateway must return ok=False with gateway_unreachable."""
        from whatsapp.setup_views import _request_qr_and_store_session

        acc = _make_account(self.user, phone="919900000003")
        ok, payload, is_conn = _request_qr_and_store_session(account=acc)

        self.assertFalse(ok)
        self.assertFalse(is_conn)
        self.assertEqual(payload, "gateway_unreachable")
        acc.refresh_from_db()
        self.assertEqual(acc.status, WhatsAppAccount.Status.DISCONNECTED)

    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    def test_dashboard_flow_no_false_qr_not_ready_for_disconnected_session(self, mock_qr, mock_status, mock_avail):
        """Full dashboard POST must NOT produce 'gateway offline or QR request failed: qr_not_ready' for disconnected session."""
        from whatsapp.providers.web_gateway import GatewayResult

        mock_status.return_value = GatewayResult(ok=True, status_code=200,
            response_text='{"status":"disconnected","is_ready":false,"is_logged_in":false,"qr_image":""}')
        mock_qr.return_value = GatewayResult(ok=True, status_code=200,
            response_text="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAUA")

        resp = self.client.post(
            reverse("whatsapp:setup_wizard"),
            {"action": "quick_demo_setup", "quick_phone_number": "919876543299"},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode("utf-8")
        self.assertNotIn("gateway is offline or QR request failed", content,
            "Must not show false qr_not_ready when fresh QR is available")
        self.assertNotIn("qr_not_ready", content)

    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    def test_connected_session_in_cooldown_returns_connected_without_new_request(self, mock_qr, mock_status, mock_avail):
        """Connected session in cooldown must return connected state, not call request_qr."""
        from whatsapp.providers.web_gateway import GatewayResult
        from whatsapp.setup_views import _request_qr_and_store_session, _QR_INIT_COOLDOWN

        acc = _make_account(self.user, phone="919900000005")
        _QR_INIT_COOLDOWN[str(acc.id)] = time.time() - 1.0
        mock_status.return_value = GatewayResult(ok=True, status_code=200,
            response_text='{"status":"ready","is_ready":true,"is_logged_in":true,"qr_image":""}')

        ok, payload, is_conn = _request_qr_and_store_session(account=acc)

        self.assertTrue(ok)
        self.assertTrue(is_conn)
        mock_qr.assert_not_called()

    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    def test_initializing_status_with_no_image_falls_through_to_fresh_request(self, mock_qr, mock_status, mock_avail):
        """Initializing session with qr_image='' must fall through to request_qr()."""
        from whatsapp.providers.web_gateway import GatewayResult
        from whatsapp.setup_views import _request_qr_and_store_session, _QR_INIT_COOLDOWN

        acc = _make_account(self.user, phone="919900000006")
        _QR_INIT_COOLDOWN[str(acc.id)] = time.time() - 1.0
        mock_status.return_value = GatewayResult(ok=True, status_code=200,
            response_text='{"status":"initializing","is_ready":false,"is_logged_in":false,"qr_image":""}')
        mock_qr.return_value = GatewayResult(ok=True, status_code=200,
            response_text="data:image/png;base64,FRESHQRIMAGE==")

        ok, payload, is_conn = _request_qr_and_store_session(account=acc)

        self.assertTrue(ok)
        self.assertFalse(is_conn)
        self.assertTrue(payload.startswith("data:image"))
        mock_qr.assert_called_once()

    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    def test_error_payload_does_not_expose_secrets_or_qr_data(self, mock_qr, mock_status, mock_avail):
        """On gateway error after cooldown bypass, payload must not contain QR data or credentials."""
        from whatsapp.providers.web_gateway import GatewayResult
        from whatsapp.setup_views import _request_qr_and_store_session, _QR_INIT_COOLDOWN

        acc = _make_account(self.user, phone="919900000007")
        _QR_INIT_COOLDOWN[str(acc.id)] = time.time() - 1.0
        mock_status.return_value = GatewayResult(ok=True, status_code=200,
            response_text='{"status":"disconnected","is_ready":false,"qr_image":""}')
        mock_qr.return_value = GatewayResult(ok=False, status_code=503, response_text="gateway_unreachable")

        ok, payload, is_conn = _request_qr_and_store_session(account=acc)

        self.assertFalse(ok)
        self.assertNotIn("data:image", (payload or ""))
        self.assertNotIn("Bearer", (payload or ""))
        self.assertNotIn("api_key", (payload or "").lower())
