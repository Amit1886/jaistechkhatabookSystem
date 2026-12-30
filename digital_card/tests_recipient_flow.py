from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from khataapp.models import FieldAgent, Party
from .access import can_manage_card
from .models import DigitalCard, UniversalProfile
from .services import UniversalProfileSyncService, create_default_digital_card, generate_card_qr_data_uri


class RecipientCardFlowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(username="card-manager", email="manager@example.com", password="test-pass-123")
        self.agent_user = User.objects.create_user(username="card-agent", email="agent@example.com", password="test-pass-123")

    def test_manager_creates_one_reusable_customer_card(self):
        party = Party.objects.create(owner=self.manager, party_type="customer", name="Customer One", mobile="9999999999")
        self.client.force_login(self.manager)
        url = reverse("digital_card:card_create")
        first = self.client.post(url, {"recipient_type": "customer", "recipient_id": party.pk, "template_slug": "modern"})
        second = self.client.post(url, {"recipient_type": "customer", "recipient_id": party.pk, "template_slug": "modern"})
        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)
        self.assertEqual(UniversalProfile.objects.filter(display_name="Customer One").count(), 1)
        self.assertEqual(DigitalCard.objects.filter(profile__display_name="Customer One").count(), 1)

    def test_manager_and_agent_can_manage_linked_agent_card(self):
        agent = FieldAgent.objects.create(owner=self.manager, user=self.agent_user, role="staff", mobile="8888888888")
        profile = UniversalProfileSyncService.sync_from_field_agent(agent)
        card = create_default_digital_card(profile)
        self.assertTrue(can_manage_card(self.manager, card))
        self.assertTrue(can_manage_card(self.agent_user, card))

    def test_request_qr_uses_actual_public_url(self):
        profile = UniversalProfileSyncService.sync_from_user(self.manager)
        card = create_default_digital_card(profile)
        response = self.client.get(reverse("public_card:card_print", kwargs={"slug": card.slug}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "data:image/png;base64,")
