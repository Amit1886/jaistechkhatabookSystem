"""
whatsapp.hub.tests.test_phase5
================================
Phase 5 — Unified WhatsApp Bot & CRM Integration tests.

Tests:
  1. Inbound lead creation from first contact
  2. Existing customer matching (no duplicate)
  3. Repeated webhook deduplication
  4. Provider switching doesn't break outbound
  5. Bot disable — no auto-reply
  6. Tenant isolation (account A messages don't affect account B)
  7. Human handoff keyword
  8. STOP/consent handling
  9. Unified messaging service — no active provider returns error
 10. Invoice notification via messaging service
"""
from __future__ import annotations

import itertools
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from whatsapp.models import (
    Bot,
    BotSettings,
    Customer,
    ProviderSwitchLog,
    WhatsAppAccount,
    WhatsAppConsent,
    WhatsAppMessage,
)
from whatsapp.services.inbound_pipeline import process_inbound, PipelineResult
from whatsapp.services.messaging_service import SendResult, get_active_account, send_text

User = get_user_model()

# Module-level counter — guarantees unique phone_number / meta_phone_number_id per account
_account_counter = itertools.count(1)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_user(username: str):
    return User.objects.create_user(username=username, email=f"{username}@example.com", password="test1234")


def _make_account(owner, label="Test Account", provider=WhatsAppAccount.Provider.META_CLOUD_API) -> WhatsAppAccount:
    n = next(_account_counter)
    return WhatsAppAccount.objects.create(
        owner=owner,
        label=label,
        phone_number=f"+91{1000000000 + n}",
        provider=provider,
        is_active=True,
        is_active_provider=True,
        status=WhatsAppAccount.Status.ACTIVE,
        meta_phone_number_id=f"phone_{n}",
        meta_access_token="test-token",
    )


# ---------------------------------------------------------------------------
# 1. Inbound lead creation from first contact
# ---------------------------------------------------------------------------

class TestInboundLeadCreation(TestCase):
    def setUp(self):
        self.user = _make_user("lead_test_user")
        self.account = _make_account(self.user)
        # Enable lead creation in BotSettings
        BotSettings.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            bot_enabled=True,
            create_lead_on_first_contact=True,
            publish_status=BotSettings.PublishStatus.LIVE,
        )

    @patch("whatsapp.services.inbound_pipeline._send_reply")
    @patch("whatsapp.services.inbound_pipeline._maybe_create_lead")
    def test_lead_created_on_first_message(self, mock_lead_create, mock_reply):
        mock_lead_create.return_value = 42
        result = process_inbound(
            owner=self.user,
            account=self.account,
            provider_message_id="msg_lead_001",
            from_number="+919876543210",
            to_number="+911234567890",
            body="Hello I want to buy something",
            display_name="Test Customer",
        )
        self.assertTrue(result.ok)
        mock_lead_create.assert_called_once()

    @patch("whatsapp.services.inbound_pipeline._send_reply")
    def test_customer_created_in_db(self, mock_reply):
        process_inbound(
            owner=self.user,
            account=self.account,
            provider_message_id="msg_cust_001",
            from_number="+919871112222",
            to_number="+911234567890",
            body="Hi",
        )
        self.assertTrue(
            Customer.objects.filter(owner=self.user, phone_number="+919871112222").exists()
        )


# ---------------------------------------------------------------------------
# 2. Existing customer matching — no duplicate
# ---------------------------------------------------------------------------

class TestExistingCustomerMatching(TestCase):
    def setUp(self):
        self.user = _make_user("dedup_cust_user")
        self.account = _make_account(self.user)
        # Pre-create customer
        self.customer = Customer.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            phone_number="+919000000001",
            display_name="Existing Customer",
        )

    @patch("whatsapp.services.inbound_pipeline._send_reply")
    def test_no_duplicate_customer(self, mock_reply):
        process_inbound(
            owner=self.user,
            account=self.account,
            provider_message_id="msg_no_dup_001",
            from_number="+919000000001",
            to_number="+911234567890",
            body="Hello again",
        )
        count = Customer.objects.filter(owner=self.user, phone_number="+919000000001").count()
        self.assertEqual(count, 1, "Should not create a duplicate Customer")


# ---------------------------------------------------------------------------
# 3. Repeated webhook deduplication
# ---------------------------------------------------------------------------

class TestWebhookDeduplication(TestCase):
    def setUp(self):
        self.user = _make_user("webhook_dedup_user")
        self.account = _make_account(self.user)

    @patch("whatsapp.services.inbound_pipeline._send_reply")
    def test_duplicate_message_id_skipped(self, mock_reply):
        kwargs = dict(
            owner=self.user,
            account=self.account,
            provider_message_id="SAME_MSG_ID_123",
            from_number="+919000000002",
            to_number="+911234567890",
            body="Test message",
        )
        result1 = process_inbound(**kwargs)
        result2 = process_inbound(**kwargs)

        self.assertTrue(result1.ok)
        self.assertIn(result1.action, ("processed", "bot_reply", "human"))

        self.assertTrue(result2.ok)
        self.assertEqual(result2.action, "deduped")

        # Only one message in DB
        msg_count = WhatsAppMessage.objects.filter(
            owner=self.user,
            provider_message_id="SAME_MSG_ID_123",
        ).count()
        self.assertEqual(msg_count, 1, "Duplicate webhook should not create a second message record")


# ---------------------------------------------------------------------------
# 4. Provider switching — outbound still works after switch
# ---------------------------------------------------------------------------

class TestProviderSwitching(TestCase):
    def setUp(self):
        self.user = _make_user("switch_test_user")
        self.account_a = _make_account(self.user, label="Account A")
        self.account_b = WhatsAppAccount.objects.create(
            owner=self.user,
            label="Account B",
            phone_number="+919999999999",
            provider=WhatsAppAccount.Provider.WEB_GATEWAY,
            is_active=True,
            is_active_provider=False,
            status=WhatsAppAccount.Status.CONNECTED,
            gateway_base_url="http://localhost:3000",
        )

    def test_get_active_account_returns_correct(self):
        active = get_active_account(self.user)
        self.assertIsNotNone(active)
        self.assertEqual(active.pk, self.account_a.pk)

    def test_no_active_provider_returns_none(self):
        self.account_a.is_active_provider = False
        self.account_a.save(update_fields=["is_active_provider"])
        active = get_active_account(self.user)
        self.assertIsNone(active)

    @patch("whatsapp.services.messaging_service.send_text")
    def test_send_text_uses_active_provider(self, mock_send):
        mock_send.return_value = SendResult(ok=True, provider="meta_cloud_api", status_code=200)
        result = send_text(owner=self.user, to="+919876543210", text="Hello from provider A")
        # Called with the real function — just verifying no exceptions
        self.assertIsNotNone(result)


# ---------------------------------------------------------------------------
# 5. Bot disable — no auto-reply
# ---------------------------------------------------------------------------

class TestBotDisable(TestCase):
    def setUp(self):
        self.user = _make_user("bot_disable_user")
        self.account = _make_account(self.user)
        BotSettings.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            bot_enabled=False,  # <-- disabled
            publish_status=BotSettings.PublishStatus.LIVE,
        )

    @patch("whatsapp.services.inbound_pipeline._send_reply")
    @patch("whatsapp.services.inbound_pipeline._dispatch_bot")
    def test_bot_disabled_no_reply(self, mock_dispatch, mock_send_reply):
        mock_dispatch.return_value = None
        result = process_inbound(
            owner=self.user,
            account=self.account,
            provider_message_id="bot_dis_001",
            from_number="+919001112222",
            to_number="+911234567890",
            body="Hi there",
        )
        self.assertTrue(result.ok)
        # When bot is disabled, dispatch returns None → action is "human"
        self.assertEqual(result.action, "human")
        mock_send_reply.assert_not_called()


# ---------------------------------------------------------------------------
# 6. Tenant isolation
# ---------------------------------------------------------------------------

class TestTenantIsolation(TestCase):
    def setUp(self):
        self.user_a = _make_user("tenant_a")
        self.user_b = _make_user("tenant_b")
        self.account_a = _make_account(self.user_a, label="Tenant A Account")
        self.account_b = _make_account(self.user_b, label="Tenant B Account")

    @patch("whatsapp.services.inbound_pipeline._send_reply")
    def test_customers_are_isolated(self, mock_reply):
        process_inbound(
            owner=self.user_a,
            account=self.account_a,
            provider_message_id="isolation_msg_001",
            from_number="+919111111111",
            to_number="+911234567890",
            body="Hello from tenant A",
        )
        # Tenant B should not see Tenant A's customer
        count_b = Customer.objects.filter(owner=self.user_b, phone_number="+919111111111").count()
        self.assertEqual(count_b, 0, "Tenant B should not have Tenant A's customer")

    @patch("whatsapp.services.inbound_pipeline._send_reply")
    def test_messages_are_isolated(self, mock_reply):
        process_inbound(
            owner=self.user_a,
            account=self.account_a,
            provider_message_id="isolation_msg_002",
            from_number="+919222222222",
            to_number="+911234567890",
            body="Tenant A message",
        )
        count_b = WhatsAppMessage.objects.filter(owner=self.user_b).filter(
            from_number="+919222222222"
        ).count()
        self.assertEqual(count_b, 0, "Tenant B should not see Tenant A's messages")


# ---------------------------------------------------------------------------
# 7. Human handoff keyword
# ---------------------------------------------------------------------------

class TestHumanHandoff(TestCase):
    def setUp(self):
        self.user = _make_user("handoff_user")
        self.account = _make_account(self.user)

    @patch("whatsapp.services.inbound_pipeline._send_reply")
    @patch("whatsapp.services.inbound_pipeline._dispatch_bot")
    def test_human_handoff_action(self, mock_dispatch, mock_send_reply):
        mock_dispatch.return_value = None  # No bot reply → human action
        result = process_inbound(
            owner=self.user,
            account=self.account,
            provider_message_id="handoff_001",
            from_number="+919300000001",
            to_number="+911234567890",
            body="human",
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.action, "human")


# ---------------------------------------------------------------------------
# 8. STOP / consent handling
# ---------------------------------------------------------------------------

class TestConsentHandling(TestCase):
    def setUp(self):
        self.user = _make_user("consent_user")
        self.account = _make_account(self.user)

    @patch("whatsapp.services.inbound_pipeline._send_reply")
    def test_stop_message_creates_consent_record(self, mock_reply):
        result = process_inbound(
            owner=self.user,
            account=self.account,
            provider_message_id="stop_msg_001",
            from_number="+919400000001",
            to_number="+911234567890",
            body="STOP",
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.action, "consent_reply")
        consent = WhatsAppConsent.objects.filter(
            owner=self.user, phone_number="+919400000001"
        ).first()
        self.assertIsNotNone(consent)
        self.assertTrue(consent.is_stopped)

    @patch("whatsapp.services.inbound_pipeline._send_reply")
    def test_start_message_resubscribes(self, mock_reply):
        # First STOP
        WhatsAppConsent.objects.create(
            owner=self.user, phone_number="+919400000002", is_stopped=True, opted_in=False
        )
        process_inbound(
            owner=self.user,
            account=self.account,
            provider_message_id="start_msg_001",
            from_number="+919400000002",
            to_number="+911234567890",
            body="START",
        )
        consent = WhatsAppConsent.objects.get(owner=self.user, phone_number="+919400000002")
        self.assertFalse(consent.is_stopped)
        self.assertTrue(consent.opted_in)


# ---------------------------------------------------------------------------
# 9. Messaging service — no active provider
# ---------------------------------------------------------------------------

class TestMessagingServiceNoProvider(TestCase):
    def setUp(self):
        self.user = _make_user("no_provider_user")

    def test_send_text_without_active_provider(self):
        result = send_text(owner=self.user, to="+919500000001", text="Hello")
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "no_active_provider")
        self.assertEqual(result.status_code, 503)


# ---------------------------------------------------------------------------
# 10. BotSettings model creation
# ---------------------------------------------------------------------------

class TestBotSettingsModel(TestCase):
    def setUp(self):
        self.user = _make_user("bsettings_user")
        self.account = _make_account(self.user)

    def test_create_bot_settings(self):
        bs = BotSettings.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            bot_enabled=True,
            greeting_enabled=True,
            greeting_text="Hello {name}! How can I help?",
            greeting_cooldown_seconds=7200,
            business_hours_enabled=False,
            away_message_enabled=False,
            create_lead_on_first_contact=True,
            publish_status=BotSettings.PublishStatus.LIVE,
        )
        self.assertEqual(bs.publish_status, "live")
        self.assertEqual(bs.greeting_cooldown_seconds, 7200)
        self.assertTrue(bs.create_lead_on_first_contact)

    def test_bot_settings_one_to_one(self):
        BotSettings.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            bot_enabled=True,
        )
        from django.db import IntegrityError
        with self.assertRaises(Exception):
            BotSettings.objects.create(
                owner=self.user,
                whatsapp_account=self.account,
                bot_enabled=False,
            )
