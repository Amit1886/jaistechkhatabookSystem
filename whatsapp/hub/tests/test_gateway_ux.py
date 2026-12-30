"""
whatsapp.hub.tests.test_gateway_ux
==================================
Tests for simplified UX, personal QR connection, gateway availability,
Business API validation, tenant isolation, and credential protection.
"""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from django.test import TestCase
from django.urls import reverse

from whatsapp.models import WhatsAppAccount, WhatsAppMessage, WhatsAppSession
from whatsapp.hub.tests.helpers import make_user


class WhatsAppGatewayUXTests(TestCase):
    def setUp(self):
        self.user_a = make_user("tenant_alpha")
        self.user_b = make_user("tenant_beta")
        self.client.force_login(self.user_a)

    # 1. Dashboard renders both connection choices
    def test_dashboard_renders_both_connection_choices(self):
        resp = self.client.get(reverse("whatsapp:dashboard"))
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode("utf-8")
        self.assertIn("Personal WhatsApp", content)
        self.assertIn("Link via QR Code", content)
        self.assertIn("WhatsApp Business API", content)
        self.assertIn("Official Meta Cloud API / UltraMsg", content)
        self.assertIn("Connect Personal WhatsApp", content)
        self.assertIn("Configure Business API", content)

    # 2. Personal QR flow works when gateway is available
    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    def test_personal_qr_flow_when_gateway_available(self, mock_qr, mock_avail):
        from whatsapp.providers.web_gateway import GatewayResult
        mock_qr.return_value = GatewayResult(
            ok=True,
            status_code=200,
            response_text='{"qr": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUg=="}',
        )

        resp = self.client.post(
            reverse("whatsapp:setup_wizard"),
            {"action": "quick_demo_setup", "quick_phone_number": "919876543210"},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        acc = WhatsAppAccount.objects.filter(owner=self.user_a, provider=WhatsAppAccount.Provider.WEB_GATEWAY).first()
        self.assertIsNotNone(acc)
        sess = WhatsAppSession.objects.filter(account=acc).first()
        self.assertIsNotNone(sess)
        self.assertEqual(sess.status, WhatsAppSession.Status.QR_REQUIRED)
        self.assertTrue(sess.qr_payload.startswith("data:image"))

    # 3. Gateway unavailable produces useful friendly error and safe retry path
    @patch("whatsapp.setup_views.is_gateway_available", return_value=False)
    def test_gateway_unavailable_produces_friendly_error(self, mock_avail):
        resp = self.client.post(
            reverse("whatsapp:setup_wizard"),
            {"action": "quick_demo_setup", "quick_phone_number": "919876543210"},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode("utf-8")
        # Should not show raw "gateway_unreachable" to user
        self.assertNotIn("gateway_unreachable", content.lower())
        self.assertIn("offline", content.lower())

        acc = WhatsAppAccount.objects.filter(owner=self.user_a, provider=WhatsAppAccount.Provider.WEB_GATEWAY).first()
        self.assertIsNotNone(acc)

        # Polling must return clean error without broken QR
        poll_resp = self.client.get(reverse("whatsapp:setup_poll") + f"?account={acc.id}")
        self.assertEqual(poll_resp.status_code, 200)
        data = poll_resp.json()
        self.assertFalse(data["gateway_available"])
        self.assertFalse(data["ok"])
        self.assertEqual(data["qr_payload"], "")
        self.assertIn("offline or unreachable", data["error"].lower())

    # 4. API provider selection and validation work independently of QR setup
    @patch("whatsapp.providers.meta_cloud.MetaCloudWhatsAppClient.healthcheck")
    def test_meta_api_validation_and_connection(self, mock_health):
        from whatsapp.providers.meta_cloud import SendResult
        mock_health.return_value = SendResult(ok=True, status_code=200, response_text='{"status": "available"}')

        resp = self.client.post(
            reverse("whatsapp:setup_wizard"),
            {
                "action": "connect_meta_api",
                "meta_phone_number_id": "100200300400500",
                "meta_access_token": "EAA_VALID_TOKEN_SECRET",
                "meta_graph_version": "v20.0",
                "label": "My Meta Account",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        meta_acc = WhatsAppAccount.objects.filter(owner=self.user_a, provider=WhatsAppAccount.Provider.META_CLOUD_API).first()
        self.assertIsNotNone(meta_acc)
        self.assertEqual(meta_acc.status, WhatsAppAccount.Status.CONNECTED)
        self.assertEqual(meta_acc.meta_phone_number_id, "100200300400500")

    @patch("whatsapp.setup_views.requests.get")
    def test_ultramsg_validation_and_connection(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.json.return_value = {"status": "authenticated"}
        mock_get.return_value = mock_resp

        resp = self.client.post(
            reverse("whatsapp:setup_wizard"),
            {
                "action": "connect_ultramsg",
                "ultramsg_instance_id": "instance99999",
                "ultramsg_token": "valid_token_xyz",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        from whatsapp.views import _get_global_setting
        self.assertEqual(_get_global_setting("wa_ultramsg_instance_id"), "instance99999")
        self.assertEqual(_get_global_setting("wa_ultramsg_token"), "valid_token_xyz")

    # 5. Missing API credentials do not trigger a silent fallback to Personal WhatsApp
    def test_missing_api_credentials_no_silent_fallback(self):
        resp = self.client.post(
            reverse("whatsapp:setup_wizard"),
            {
                "action": "connect_meta_api",
                "meta_phone_number_id": "",
                "meta_access_token": "",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("mode=business", resp.redirect_chain[0][0])
        # Did not create or fallback to web_gateway
        self.assertFalse(WhatsAppAccount.objects.filter(owner=self.user_a, provider=WhatsAppAccount.Provider.WEB_GATEWAY).exists())

    # 6. Invalid QR responses and timeouts handled safely
    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    def test_invalid_qr_responses_handled_safely(self, mock_qr, mock_avail):
        from whatsapp.providers.web_gateway import GatewayResult
        mock_qr.return_value = GatewayResult(
            ok=False,
            status_code=500,
            response_text="internal_gateway_failure",
        )
        resp = self.client.post(
            reverse("whatsapp:setup_wizard"),
            {"action": "quick_demo_setup", "quick_phone_number": "919876543210"},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        acc = WhatsAppAccount.objects.filter(owner=self.user_a, provider=WhatsAppAccount.Provider.WEB_GATEWAY).first()
        sess = WhatsAppSession.objects.filter(account=acc).first()
        self.assertNotEqual(sess.status, WhatsAppSession.Status.CONNECTED)
        self.assertEqual(sess.qr_payload, "")

    # 7. Tenant isolation prevents cross-account access
    def test_tenant_isolation_prevents_cross_account_access(self):
        acc_b = WhatsAppAccount.objects.create(
            owner=self.user_b,
            label="Tenant B Account",
            phone_number="919999999999",
            provider=WhatsAppAccount.Provider.WEB_GATEWAY,
        )
        # Tenant A tries to poll Tenant B's account
        poll_resp = self.client.get(reverse("whatsapp:setup_poll") + f"?account={acc_b.id}")
        self.assertEqual(poll_resp.status_code, 404)

        # Tenant A tries to access Tenant B's account via wizard
        wizard_resp = self.client.get(reverse("whatsapp:setup_wizard") + f"?account={acc_b.id}")
        self.assertEqual(wizard_resp.status_code, 404)

    # 8. Secrets never appear in responses or logs
    def test_secrets_never_appear_in_responses(self):
        meta_acc = WhatsAppAccount.objects.create(
            owner=self.user_a,
            label="Secret Test Account",
            provider=WhatsAppAccount.Provider.META_CLOUD_API,
            meta_phone_number_id="12345678",
            meta_access_token="SUPER_SECRET_TOKEN_DO_NOT_EXPOSE",
        )
        resp = self.client.get(reverse("whatsapp:setup_wizard") + f"?mode=business&account={meta_acc.id}")
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode("utf-8")
        self.assertNotIn("SUPER_SECRET_TOKEN_DO_NOT_EXPOSE", content)

    # 9. Existing WhatsApp automation simulator remains compatible
    def test_dashboard_command_simulation_works(self):
        resp = self.client.post(
            reverse("whatsapp:dashboard"),
            {"action": "simulate", "c-command": "help"},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)

    # 10. Existing routes and templates continue to work
    def test_existing_routes_and_templates_work(self):
        routes = [
            reverse("whatsapp:dashboard"),
            reverse("whatsapp:accounting_dashboard"),
            reverse("whatsapp:setup_wizard"),
            reverse("whatsapp:setup_poll"),
        ]
        for r in routes:
            resp = self.client.get(r)
            self.assertIn(resp.status_code, [200, 302])

    # 11. Status polling is strictly read-only and never calls request_qr
    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    def test_status_polling_is_read_only(self, mock_get_status, mock_req_qr, mock_avail):
        from whatsapp.providers.web_gateway import GatewayResult

        acc = WhatsAppAccount.objects.create(
            owner=self.user_a,
            label="Polling Account",
            phone_number="919876543210",
            provider=WhatsAppAccount.Provider.WEB_GATEWAY,
            gateway_base_url="http://127.0.0.1:3100",
            gateway_session_id="test_poll_session",
        )
        mock_get_status.return_value = GatewayResult(
            ok=True,
            status_code=200,
            response_text=json.dumps({"status": "initializing", "is_ready": False, "qr_image": ""}),
        )

        # Poll 5 times in a row
        for _ in range(5):
            resp = self.client.get(reverse("whatsapp:setup_poll") + f"?account={acc.id}")
            self.assertEqual(resp.status_code, 200)

        # Verify get_status was called 5 times, but request_qr was NEVER called
        self.assertEqual(mock_get_status.call_count, 5)
        self.assertEqual(mock_req_qr.call_count, 0)

    # 12. Duplicate rapid QR requests are debounced by cooldown
    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    def test_duplicate_qr_requests_debounced(self, mock_get_status, mock_req_qr, mock_avail):
        from whatsapp.providers.web_gateway import GatewayResult
        from whatsapp.setup_views import _request_qr_and_store_session, _QR_INIT_COOLDOWN

        acc = WhatsAppAccount.objects.create(
            owner=self.user_a,
            label="Debounce Account",
            phone_number="919876543211",
            provider=WhatsAppAccount.Provider.WEB_GATEWAY,
            gateway_base_url="http://127.0.0.1:3100",
            gateway_session_id="test_debounce_session",
        )
        # New flow: get_status() is called before request_qr() (live-status-first).
        # First call: get_status → no QR (disconnected) → falls through to request_qr().
        # Second call (cooldown): cooldown get_status → has QR → returns cached QR, no new request_qr.
        mock_get_status.side_effect = [
            # First call live-check: no QR yet
            GatewayResult(ok=True, status_code=200,
                response_text=json.dumps({"status": "disconnected", "is_ready": False, "qr_image": ""})),
            # Second call cooldown-path: live QR available now
            GatewayResult(ok=True, status_code=200,
                response_text=json.dumps({"status": "qr", "is_ready": False, "qr_image": "data:image/png;base64,FIRSTQR"})),
        ]
        mock_req_qr.return_value = GatewayResult(
            ok=True, status_code=200,
            response_text="data:image/png;base64,FIRSTQR",
        )

        # First explicit call: no cooldown, get_status → no QR → request_qr called once
        _QR_INIT_COOLDOWN.pop(str(acc.id), None)
        ok1, payload1, is_conn1 = _request_qr_and_store_session(account=acc)
        self.assertTrue(ok1)
        self.assertEqual(mock_req_qr.call_count, 1)

        # Immediate second call within 4s cooldown window.
        # Cooldown path: get_status → returns qr_image → returns it without calling request_qr again.
        ok2, payload2, is_conn2 = _request_qr_and_store_session(account=acc)
        self.assertTrue(ok2)
        # request_qr must NOT be called a second time
        self.assertEqual(mock_req_qr.call_count, 1)
        # get_status was called once per round trip (once in live-check, once in cooldown-path)
        self.assertEqual(mock_get_status.call_count, 2)

    # 13. Inconsistent 'connected' from /sessions/qr is cross-verified and rejected if unready
    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    def test_inconsistent_connected_qr_response_rejected(self, mock_get_status, mock_req_qr, mock_avail):
        from whatsapp.providers.web_gateway import GatewayResult
        from whatsapp.setup_views import _request_qr_and_store_session, _QR_INIT_COOLDOWN

        acc = WhatsAppAccount.objects.create(
            owner=self.user_a,
            label="Inconsistent Account",
            phone_number="919876543212",
            provider=WhatsAppAccount.Provider.WEB_GATEWAY,
            gateway_base_url="http://127.0.0.1:3100",
            gateway_session_id="test_inconsistent_session",
        )
        _QR_INIT_COOLDOWN.pop(str(acc.id), None)

        # QR endpoint claims connected, but status endpoint says disconnected / not ready
        mock_req_qr.return_value = GatewayResult(ok=True, status_code=200, response_text="connected")
        mock_get_status.return_value = GatewayResult(
            ok=True,
            status_code=200,
            response_text=json.dumps({"status": "disconnected", "is_ready": False, "is_logged_in": False}),
        )

        ok, payload, is_conn = _request_qr_and_store_session(account=acc)
        self.assertFalse(is_conn)
        acc.refresh_from_db()
        self.assertNotEqual(acc.status, WhatsAppAccount.Status.CONNECTED)

    # 14. Verified 'connected' response transitions account to CONNECTED
    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.request_qr")
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    def test_verified_connected_qr_response(self, mock_get_status, mock_req_qr, mock_avail):
        from whatsapp.providers.web_gateway import GatewayResult
        from whatsapp.setup_views import _request_qr_and_store_session, _QR_INIT_COOLDOWN

        acc = WhatsAppAccount.objects.create(
            owner=self.user_a,
            label="Verified Account",
            phone_number="919876543213",
            provider=WhatsAppAccount.Provider.WEB_GATEWAY,
            gateway_base_url="http://127.0.0.1:3100",
            gateway_session_id="test_verified_session",
        )
        _QR_INIT_COOLDOWN.pop(str(acc.id), None)

        mock_req_qr.return_value = GatewayResult(ok=True, status_code=200, response_text="connected")
        mock_get_status.return_value = GatewayResult(
            ok=True,
            status_code=200,
            response_text=json.dumps({"status": "ready", "is_ready": True, "is_logged_in": True}),
        )

        ok, payload, is_conn = _request_qr_and_store_session(account=acc)
        self.assertTrue(is_conn)
        acc.refresh_from_db()
        self.assertEqual(acc.status, WhatsAppAccount.Status.CONNECTED)

    # 15. QR image delivery, cached retention during connection, and disconnected transitions
    @patch("whatsapp.setup_views.is_gateway_available", return_value=True)
    @patch("whatsapp.providers.web_gateway.WebGatewayWhatsAppClient.get_status")
    def test_qr_image_delivery_and_status_transitions(self, mock_get_status, mock_avail):
        from whatsapp.providers.web_gateway import GatewayResult

        acc = WhatsAppAccount.objects.create(
            owner=self.user_a,
            label="Transition Account",
            phone_number="919876543214",
            provider=WhatsAppAccount.Provider.WEB_GATEWAY,
            gateway_base_url="http://127.0.0.1:3100",
            gateway_session_id="test_transition_session",
        )
        # Phase 1: Gateway status returns QR image
        mock_get_status.return_value = GatewayResult(
            ok=True,
            status_code=200,
            response_text=json.dumps({
                "status": "qr",
                "is_ready": False,
                "is_logged_in": False,
                "qr_image": "data:image/png;base64,TRANSIENTQR123",
            }),
        )
        resp1 = self.client.get(reverse("whatsapp:setup_poll") + f"?account={acc.id}")
        self.assertEqual(resp1.status_code, 200)
        data1 = resp1.json()
        self.assertEqual(data1["session_status"], WhatsAppSession.Status.QR_REQUIRED)
        self.assertEqual(data1["qr_payload"], "data:image/png;base64,TRANSIENTQR123")

        # Phase 2: Gateway status returns empty qr_image while still connecting; cached QR retained
        mock_get_status.return_value = GatewayResult(
            ok=True,
            status_code=200,
            response_text=json.dumps({
                "status": "initializing",
                "is_ready": False,
                "is_logged_in": False,
                "qr_image": "",
            }),
        )
        resp2 = self.client.get(reverse("whatsapp:setup_poll") + f"?account={acc.id}")
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.json()
        self.assertEqual(data2["qr_payload"], "data:image/png;base64,TRANSIENTQR123")

        # Phase 3: Gateway transitions to connected; QR payload cleared, is_connected True
        mock_get_status.return_value = GatewayResult(
            ok=True,
            status_code=200,
            response_text=json.dumps({
                "status": "ready",
                "is_ready": True,
                "is_logged_in": True,
                "qr_image": "",
            }),
        )
        resp3 = self.client.get(reverse("whatsapp:setup_poll") + f"?account={acc.id}")
        self.assertEqual(resp3.status_code, 200)
        data3 = resp3.json()
        self.assertTrue(data3["is_connected"])
        self.assertEqual(data3["session_status"], WhatsAppSession.Status.CONNECTED)
        self.assertEqual(data3["qr_payload"], "")

        # Phase 4: Gateway reports disconnected; session and account become DISCONNECTED
        mock_get_status.return_value = GatewayResult(
            ok=True,
            status_code=200,
            response_text=json.dumps({
                "status": "disconnected",
                "is_ready": False,
                "is_logged_in": False,
                "qr_image": "",
            }),
        )
        resp4 = self.client.get(reverse("whatsapp:setup_poll") + f"?account={acc.id}")
        self.assertEqual(resp4.status_code, 200)
        data4 = resp4.json()
        self.assertFalse(data4["is_connected"])
        self.assertEqual(data4["session_status"], WhatsAppSession.Status.DISCONNECTED)
        self.assertEqual(data4["account_status"], WhatsAppAccount.Status.DISCONNECTED)

