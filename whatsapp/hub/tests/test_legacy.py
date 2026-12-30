"""
whatsapp.hub.tests.test_legacy
================================
Tests that the existing (legacy) WhatsApp provider behavior is unchanged.

Requirement §E-7: Legacy provider behavior remains unchanged.

These tests confirm that:
  - Existing webhooks still route correctly
  - Existing provider_clients.send_text / send_document_link still work
  - Existing BroadcastCampaign model still functions
  - Hub is purely additive — no existing functionality regressed
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from django.test import TestCase

from whatsapp.models import WhatsAppAccount
from .helpers import make_meta_account, make_gateway_account, make_user


class LegacyProviderClientsTests(TestCase):
    """
    whatsapp.services.provider_clients must still work exactly as before —
    the hub must not interfere with it.
    """

    def setUp(self):
        self.user = make_user("legacy_user")
        self.meta = make_meta_account(self.user, phone="9190000000050")

    def test_get_outbound_client_returns_meta_client(self):
        """Legacy get_outbound_client still returns MetaCloudWhatsAppClient."""
        from whatsapp.services.provider_clients import get_outbound_client
        from whatsapp.providers.meta_cloud import MetaCloudWhatsAppClient

        client = get_outbound_client(self.meta)
        self.assertIsInstance(client, MetaCloudWhatsAppClient)

    def test_get_outbound_client_returns_gateway_client(self):
        """Legacy get_outbound_client still returns WebGatewayWhatsAppClient."""
        from whatsapp.services.provider_clients import get_outbound_client
        from whatsapp.providers.web_gateway import WebGatewayWhatsAppClient

        gw = make_gateway_account(self.user, phone="9190000000051")
        client = get_outbound_client(gw)
        self.assertIsInstance(client, WebGatewayWhatsAppClient)

    def test_legacy_send_text_calls_meta_client(self):
        """send_text() in provider_clients routes to Meta Cloud (unchanged)."""
        from whatsapp.services.provider_clients import send_text
        from whatsapp.providers.meta_cloud import SendResult

        mock_result = SendResult(ok=True, status_code=200, response_text='{"messages":[{"id":"wam123"}]}', message_id="wam123")
        with patch("whatsapp.providers.meta_cloud.MetaCloudWhatsAppClient.send_text", return_value=mock_result):
            result = send_text(account=self.meta, to="919999999999", text="Hello legacy")

        self.assertTrue(result.ok)
        self.assertEqual(result.provider, WhatsAppAccount.Provider.META_CLOUD_API)

    def test_legacy_healthcheck_works(self):
        """healthcheck() in provider_clients still works."""
        from whatsapp.services.provider_clients import healthcheck
        from whatsapp.providers.meta_cloud import SendResult

        mock_result = SendResult(ok=True, status_code=200, response_text='{}', message_id="")
        with patch("whatsapp.providers.meta_cloud.MetaCloudWhatsAppClient.healthcheck", return_value=mock_result):
            result = healthcheck(self.meta)

        self.assertTrue(result.ok)


class LegacyAdapterInterfaceTests(TestCase):
    """
    Hub adapters must not break the existing providers/ low-level clients.
    Adapter wrapping must be purely additive — existing clients are still importable.
    """

    def test_meta_cloud_client_still_importable(self):
        from whatsapp.providers.meta_cloud import MetaCloudWhatsAppClient, SendResult, verify_meta_signature
        self.assertTrue(callable(MetaCloudWhatsAppClient))

    def test_web_gateway_client_still_importable(self):
        from whatsapp.providers.web_gateway import WebGatewayWhatsAppClient, GatewayResult
        self.assertTrue(callable(WebGatewayWhatsAppClient))

    def test_hub_adapter_wraps_meta_client(self):
        """MetaCloudAdapter must delegate send_text to MetaCloudWhatsAppClient."""
        from whatsapp.hub.adapters.meta_cloud_adapter import MetaCloudAdapter
        from whatsapp.providers.meta_cloud import SendResult

        adapter = MetaCloudAdapter(
            phone_number_id="FAKE_PID",
            access_token="FAKE_TOKEN",
        )
        mock_result = SendResult(ok=True, status_code=200, response_text='{"messages":[{"id":"abc"}]}', message_id="abc")
        with patch.object(adapter._client, "send_text", return_value=mock_result) as mock_send:
            result = adapter.send_text(to="919999999999", text="test")
            mock_send.assert_called_once_with(to="919999999999", text="test")
        self.assertTrue(result.ok)
        self.assertEqual(result.provider_message_id, "abc")

    def test_hub_adapter_wraps_gateway_client(self):
        """WebGatewayAdapter must delegate send_text to WebGatewayWhatsAppClient."""
        from whatsapp.hub.adapters.web_gateway_adapter import WebGatewayAdapter
        from whatsapp.providers.web_gateway import GatewayResult

        adapter = WebGatewayAdapter(base_url="http://localhost:3100")
        mock_result = GatewayResult(ok=True, status_code=200, response_text='{"ok":true}')
        with patch.object(adapter._client, "send_text", return_value=mock_result) as mock_send:
            result = adapter.send_text(to="919999999999", text="test")
            mock_send.assert_called_once_with(to="919999999999", text="test")
        self.assertTrue(result.ok)


class LegacyWebhookTests(TestCase):
    """
    Existing webhook views must still function independently of the hub.
    The hub must not alter webhook routing.
    """

    def setUp(self):
        self.user = make_user("webhook_legacy_user")
        self.meta = make_meta_account(self.user, phone="9190000000060")
        self.meta.meta_phone_number_id = "TEST_PID"
        self.meta.meta_verify_token    = "test_verify_token_123"
        self.meta.save(update_fields=["meta_phone_number_id", "meta_verify_token"])

    def test_meta_webhook_verification_still_works(self):
        """GET webhook verification challenge must still succeed."""
        from django.urls import reverse
        url = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(self.meta.id)})
        resp = self.client.get(url, {
            "hub.mode":         "subscribe",
            "hub.verify_token": "test_verify_token_123",
            "hub.challenge":    "CHALLENGE_12345",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.content.decode(), "CHALLENGE_12345")


class LegacyModelTests(TestCase):
    """Existing models (BroadcastCampaign, Bot, etc.) must still be importable and creatable."""

    def setUp(self):
        self.user = make_user("model_legacy_user")
        self.meta = make_meta_account(self.user, phone="9190000000070")

    def test_broadcast_campaign_creation(self):
        from whatsapp.models import BroadcastCampaign
        camp = BroadcastCampaign.objects.create(
            owner=self.user,
            whatsapp_account=self.meta,
            name="Legacy Test Campaign",
            status=BroadcastCampaign.Status.DRAFT,
            text="Test broadcast message",
        )
        self.assertEqual(camp.status, BroadcastCampaign.Status.DRAFT)

    def test_bot_creation(self):
        from whatsapp.models import Bot
        bot = Bot.objects.create(
            owner=self.user,
            whatsapp_account=self.meta,
            name="Legacy Bot",
        )
        self.assertEqual(bot.name, "Legacy Bot")

    def test_new_hub_fields_have_defaults(self):
        """New hub fields (is_active_provider, etc.) must have sensible defaults."""
        acc = WhatsAppAccount.objects.create(
            owner=self.user,
            provider=WhatsAppAccount.Provider.META_CLOUD_API,
            phone_number="9190000000071",
            is_active=True,
        )
        self.assertFalse(acc.is_active_provider, "Default is_active_provider must be False")
        self.assertIsNone(acc.last_health_check_at)
        self.assertEqual(acc.health_check_detail, "")
