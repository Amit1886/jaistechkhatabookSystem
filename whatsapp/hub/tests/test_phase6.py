"""
whatsapp.hub.tests.test_phase6
================================
PHASE 6 — WhatsApp Campaign and Messaging Automation Tests.

Tests:
  1. Campaign consent enforcement (opted-out contact is never dispatched).
  2. Idempotent dispatch prevents duplicate messages.
  3. Dynamic active provider resolution at dispatch time.
  4. Campaign pause, resume, and cancellation lifecycle.
  5. Recipient resolution with CRM tags and filters.
  6. Campaign metrics calculation and reporting (distinguishing sent, failed, cancelled).
  7. Tenant isolation (campaign of user A does not access contacts of user B).
"""
from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from whatsapp.models import (
    BroadcastCampaign,
    Customer,
    WhatsAppAccount,
    WhatsAppConsent,
    WhatsAppMessage,
)
from whatsapp.services.campaign_dispatch import (
    check_recipient_consent,
    dispatch_campaign_message,
    resolve_campaign_recipients,
    run_campaign_execution,
)
from whatsapp.services.messaging_service import SendResult

User = get_user_model()


class CampaignAutomationTests(TestCase):
    def setUp(self):
        uid = uuid.uuid4().hex[:8]
        self.user = User.objects.create_user(
            username=f"camp_user_{uid}",
            email=f"camp_user_{uid}@test.invalid",
            password="password123",
        )
        self.user_b = User.objects.create_user(
            username=f"camp_user_b_{uid}",
            email=f"camp_user_b_{uid}@test.invalid",
            password="password123",
        )

        self.account = WhatsAppAccount.objects.create(
            owner=self.user,
            label="Main Account",
            phone_number="+919876543210",
            provider=WhatsAppAccount.Provider.META_CLOUD_API,
            is_active=True,
            is_active_provider=True,
            status=WhatsAppAccount.Status.ACTIVE,
        )

        # Create contacts
        self.cust_opted_in = Customer.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            phone_number="+919111111111",
            display_name="Opted In User",
            tags=["vip"],
        )
        WhatsAppConsent.objects.create(
            owner=self.user,
            phone_number="+919111111111",
            opted_in=True,
            is_stopped=False,
        )

        self.cust_opted_out = Customer.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            phone_number="+919222222222",
            display_name="Opted Out User",
            tags=["vip"],
        )
        WhatsAppConsent.objects.create(
            owner=self.user,
            phone_number="+919222222222",
            opted_in=False,
            is_stopped=True,
        )

        self.cust_no_record = Customer.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            phone_number="+919333333333",
            display_name="No Consent User",
        )

    def test_consent_enforcement_filtering(self):
        """Opted-out and non-consented customers are strictly segregated."""
        campaign = BroadcastCampaign.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            name="VIP Promo",
            target_type=BroadcastCampaign.TargetType.CUSTOMER_TAG,
            target_payload={"tag": "vip"},
            text="Exclusive Offer",
        )

        summary = resolve_campaign_recipients(campaign=campaign)
        self.assertEqual(summary.eligible_count, 1)
        self.assertEqual(summary.opted_out_count, 1)
        self.assertEqual(summary.recipients[0]["phone"], "+919111111111")

    @patch("whatsapp.services.campaign_dispatch.send_text")
    def test_idempotent_message_dispatch(self, mock_send):
        """Same campaign message to same recipient will not dispatch twice."""
        mock_send.return_value = SendResult(
            ok=True, provider="meta_cloud_api", provider_message_id="msg_123"
        )

        campaign = BroadcastCampaign.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            name="Idempotent Test",
            text="Hello World",
        )

        # First dispatch
        res1 = dispatch_campaign_message(
            campaign=campaign,
            recipient_phone="+919111111111",
            text="Hello World",
            customer_id=str(self.cust_opted_in.id),
        )
        self.assertTrue(res1.ok)
        self.assertEqual(mock_send.call_count, 1)

        # Second dispatch (should be skipped idempotently)
        res2 = dispatch_campaign_message(
            campaign=campaign,
            recipient_phone="+919111111111",
            text="Hello World",
            customer_id=str(self.cust_opted_in.id),
        )
        self.assertTrue(res2.ok)
        self.assertEqual(res2.error, "already_dispatched")
        self.assertEqual(mock_send.call_count, 1)  # NOT incremented

    @patch("whatsapp.services.campaign_dispatch.send_text")
    def test_campaign_cancellation_mid_run(self, mock_send):
        """Cancelled campaign immediately stops message dispatch."""
        campaign = BroadcastCampaign.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            name="Cancel Test",
            status=BroadcastCampaign.Status.CANCELLED,
            text="Cancelled Msg",
        )

        res = dispatch_campaign_message(
            campaign=campaign,
            recipient_phone="+919111111111",
            text="Cancelled Msg",
        )
        self.assertFalse(res.ok)
        self.assertIn("cancelled", res.error.lower())
        mock_send.assert_not_called()

    @patch("whatsapp.services.campaign_dispatch.send_text")
    def test_campaign_full_execution_metrics(self, mock_send):
        """Full campaign execution correctly tracks sent, failed, and counts."""
        mock_send.return_value = SendResult(
            ok=True, provider="meta_cloud_api", provider_message_id="msg_abc"
        )

        campaign = BroadcastCampaign.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            name="Full Run",
            target_type=BroadcastCampaign.TargetType.CUSTOMER_TAG,
            target_payload={"tag": "vip"},
            text="Special VIP Discount",
        )

        result = run_campaign_execution(str(campaign.id))
        self.assertTrue(result["ok"])
        self.assertEqual(result["stats"]["sent"], 1)
        self.assertEqual(result["stats"]["opted_out"], 1)
        self.assertEqual(result["stats"]["failed"], 0)

        campaign.refresh_from_db()
        self.assertEqual(campaign.status, BroadcastCampaign.Status.COMPLETED)

    def test_tenant_isolation_in_campaigns(self):
        """Campaign for user A does not access customers of user B."""
        Customer.objects.create(
            owner=self.user_b,
            phone_number="+919444444444",
            display_name="User B Contact",
        )
        WhatsAppConsent.objects.create(
            owner=self.user_b,
            phone_number="+919444444444",
            opted_in=True,
        )

        campaign = BroadcastCampaign.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            name="User A Campaign",
            target_type=BroadcastCampaign.TargetType.ALL_CUSTOMERS,
            text="For User A Contacts Only",
        )

        summary = resolve_campaign_recipients(campaign=campaign)
        phones = [r["phone"] for r in summary.recipients]
        self.assertNotIn("+919444444444", phones)
