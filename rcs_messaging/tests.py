import hashlib
import hmac

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.platform.identity.models import Tenant
from .models import RCSAgent, RCSBrand, RCSConsent, RCSProviderAccount
from .services import can_fallback_to_sms, create_outbound_draft, record_verified_webhook, recipient_hash, rich_payload_preview, validate_rich_payload
from .governance import create_campaign_draft, create_version, review_version, submit_for_review
from .models import MessagingTemplateReview, MessagingTemplateVersion


class RCSFoundationTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="rcs-owner", email="rcs-owner@example.test", password="test-only-password")
        self.other = get_user_model().objects.create_user(username="rcs-other", email="rcs-other@example.test", password="test-only-password")
        self.tenant = Tenant.objects.create(name="RCS Tenant", slug="rcs-tenant", owner=self.owner)
        self.provider = RCSProviderAccount.objects.create(tenant=self.tenant, provider_code="mock", webhook_secret="test-webhook-secret", created_by=self.owner)
        self.brand = RCSBrand.objects.create(tenant=self.tenant, provider_account=self.provider, name="Brand", created_by=self.owner)
        self.agent = RCSAgent.objects.create(brand=self.brand, name="Agent", launch_status=RCSAgent.LaunchStatus.LAUNCHED)

    def test_rich_payload_rejects_unknown_action(self):
        with self.assertRaises(ValidationError):
            validate_rich_payload({"type": "text", "suggestions": [{"type": "shell", "label": "Bad"}]})

    def test_carousel_validation_and_local_preview(self):
        payload = {"type": "carousel", "cards": [{"title": "One"}, {"title": "Two", "media": "https://example.test/card.png"}], "suggestions": [{"type": "open_url", "label": "Open", "url": "https://example.test"}]}
        self.assertEqual(rich_payload_preview(payload), {"type": "carousel", "card_count": 2, "suggestion_count": 1, "local_only": True})
        with self.assertRaises(ValidationError):
            validate_rich_payload({"type": "carousel", "cards": [{"title": "Only one"}]})

    def test_consent_controlled_draft_and_cross_tenant_denial(self):
        phone = "+919999999999"
        RCSConsent.objects.create(tenant=self.tenant, recipient_hash=recipient_hash(phone), channel="rcs", purpose="transactional", opted_in=True)
        message, created = create_outbound_draft(actor=self.owner, tenant=self.tenant, agent=self.agent, recipient=phone, payload={"type": "text", "text": "Hello"}, idempotency_key="m-1")
        self.assertTrue(created)
        self.assertEqual(message.status, "validated")
        with self.assertRaises(PermissionDenied):
            create_outbound_draft(actor=self.other, tenant=self.tenant, agent=self.agent, recipient=phone, payload={"type": "text", "text": "Hello"}, idempotency_key="m-2")

    def test_sms_fallback_requires_separate_sms_consent(self):
        phone = "+919999999998"
        RCSConsent.objects.create(tenant=self.tenant, recipient_hash=recipient_hash(phone), channel="rcs", opted_in=True)
        self.assertFalse(can_fallback_to_sms(tenant=self.tenant, recipient=phone, purpose="transactional"))
        RCSConsent.objects.create(tenant=self.tenant, recipient_hash=recipient_hash(phone), channel="sms", opted_in=True)
        self.assertTrue(can_fallback_to_sms(tenant=self.tenant, recipient=phone, purpose="transactional"))

    def test_signed_webhook_is_verified_and_deduplicated(self):
        body = b'{"event":"delivery"}'
        signature = hmac.new(b"test-webhook-secret", body, hashlib.sha256).hexdigest()
        receipt, created = record_verified_webhook(provider_account=self.provider, event_id="evt-1", body=body, signature=signature)
        duplicate, again = record_verified_webhook(provider_account=self.provider, event_id="evt-1", body=body, signature=signature)
        self.assertTrue(created)
        self.assertFalse(again)
        self.assertEqual(receipt.pk, duplicate.pk)


class RCSHubRouteTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="rcs-hub-owner", email="rcs-hub-owner@example.test", password="test-only-password"
        )
        Tenant.objects.create(name="RCS Hub Tenant", slug="rcs-hub-tenant", owner=self.user)

    def test_authenticated_hub_renders_without_provider_dispatch(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("rcs_messaging:hub"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "RCS Business Messaging")
        self.assertContains(response, "Live delivery disabled")


class MessagingGovernanceTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="gov-owner", email="gov-owner@example.test", password="test-only-password", is_active=True)
        self.reviewer = get_user_model().objects.create_user(username="gov-reviewer", email="gov-reviewer@example.test", password="test-only-password", is_active=True)
        self.reviewer.is_superuser = True
        self.reviewer.is_staff = True
        self.reviewer.save(update_fields=["is_superuser", "is_staff"])
        self.other = get_user_model().objects.create_user(username="gov-other", email="gov-other@example.test", password="test-only-password", is_active=True)
        self.tenant = Tenant.objects.create(name="Governance Tenant", slug="governance-tenant", owner=self.owner)

    def _version(self):
        return create_version(actor=self.owner, tenant=self.tenant, source_system="content_studio", source_reference="template:1", channel="sms", content_snapshot={"text": "Hi {{name}}"})

    def test_version_increment_and_provider_status_are_separate(self):
        one = self._version()
        two = create_version(actor=self.owner, tenant=self.tenant, source_system="content_studio", source_reference="template:1", channel="sms", content_snapshot={"text": "Updated"})
        self.assertEqual((one.version_number, two.version_number), (1, 2))
        self.assertEqual(one.provider_status, MessagingTemplateVersion.ProviderStatus.NOT_SUBMITTED)

    def test_creator_cannot_approve_and_owner_can_review(self):
        version = self._version()
        submit_for_review(actor=self.owner, version=version)
        with self.assertRaises(PermissionDenied):
            review_version(actor=self.owner, version=version, action=MessagingTemplateReview.Action.APPROVED)
        approved = review_version(actor=self.reviewer, version=version, action=MessagingTemplateReview.Action.APPROVED)
        self.assertEqual(approved.status, MessagingTemplateVersion.Status.APPROVED)

    def test_approved_snapshot_is_immutable_and_campaign_copies_snapshot(self):
        version = self._version()
        submit_for_review(actor=self.owner, version=version)
        review_version(actor=self.reviewer, version=version, action=MessagingTemplateReview.Action.APPROVED)
        version.content_snapshot = {"text": "Mutated"}
        with self.assertRaises(ValidationError):
            version.save()
        campaign, created = create_campaign_draft(actor=self.owner, tenant=self.tenant, name="Draft", template_version=version, idempotency_key="campaign-1")
        self.assertTrue(created)
        self.assertEqual(campaign.content_snapshot, {"text": "Hi {{name}}"})

    def test_cross_tenant_actor_is_denied(self):
        with self.assertRaises(PermissionDenied):
            create_version(actor=self.other, tenant=self.tenant, source_system="content_studio", source_reference="template:1", channel="sms", content_snapshot={"text": "No"})
