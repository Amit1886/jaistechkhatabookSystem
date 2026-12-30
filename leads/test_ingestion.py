from django.test import TestCase

from leads.ingestion.gateway import LeadIngestionGateway
from leads.models import Lead, LeadActivity


class LeadIngestionGatewayTests(TestCase):
    def test_ingest_creates_a_lead(self):
        lead, is_new = LeadIngestionGateway.ingest(
            source="facebook",
            raw_payload={
                "name": "Rahul Kumar",
                "mobile": "9876543210",
                "email": "rahul@example.com",
                "utm_campaign": "erp-launch",
            },
            company=None,
        )

        self.assertTrue(is_new)
        self.assertEqual(Lead.objects.count(), 1)
        self.assertEqual(lead.source, Lead.Source.FACEBOOK)
        self.assertEqual(lead.utm_campaign, "erp-launch")
        self.assertTrue(LeadActivity.objects.filter(lead=lead, activity_type="created").exists())

    def test_duplicate_ingest_updates_existing_lead_without_creating_another(self):
        first, first_is_new = LeadIngestionGateway.ingest(
            source="website",
            raw_payload={"name": "Rahul", "mobile": "9876543210"},
            company=None,
        )
        second, second_is_new = LeadIngestionGateway.ingest(
            source="whatsapp",
            raw_payload={"name": "Rahul Kumar", "mobile": "9876543210", "city": "Gorakhpur"},
            company=None,
        )

        self.assertTrue(first_is_new)
        self.assertFalse(second_is_new)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Lead.objects.count(), 1)
        second.refresh_from_db()
        self.assertEqual(second.name, "Rahul")
        self.assertEqual(second.city, "Gorakhpur")
        self.assertEqual(second.interaction_count, 2)
        self.assertTrue(LeadActivity.objects.filter(lead=second, activity_type="duplicate_merged").exists())