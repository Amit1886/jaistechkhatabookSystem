import csv
import io
from decimal import Decimal
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.utils import timezone

from core_settings.models import CompanySettings
from accounts.models import UserProfile
from leads.models import Lead, LeadActivity
from leads.ingestion.gateway import LeadIngestionGateway
from leads.services import promote_lead_to_crm
from crm.models import (
    CustomerProfile,
    Deal,
    Pipeline,
    PipelineStage,
    CRMInteraction,
    LeadConversion,
)
from marketing.models import Campaign, LeadForm

User = get_user_model()


class ConnectedBusinessSystemE2ETests(TestCase):
    """
    Automated regression & end-to-end journey tests for Sections 38 & 42:
    LEAD SOURCE -> LEAD -> CUSTOMER/PARTY -> DEAL -> CAMPAIGN -> CUSTOMER 360
    """

    @classmethod
    def setUpTestData(cls):
        # 1. Tenant/Company Setup
        cls.company = CompanySettings.objects.create(company_name="Acme Global ERP")
        cls.other_company = CompanySettings.objects.create(company_name="Competitor Inc")

        # 2. Users
        cls.user = User.objects.create_user(
            username="architect_agent",
            email="agent@acmeglobal.com",
            password="securePassword123!",
            first_name="John",
            last_name="Doe",
        )
        cls.other_user = User.objects.create_user(
            username="other_agent",
            email="other@competitor.com",
            password="securePassword123!",
        )

        UserProfile.objects.create(user=cls.user, company=cls.company)
        UserProfile.objects.create(user=cls.other_user, company=cls.other_company)

        # 3. Pipeline & Stages
        cls.pipeline = Pipeline.objects.create(
            company=cls.company,
            name="Enterprise Sales Pipeline",
            is_default=True,
        )
        cls.stage_lead_in = PipelineStage.objects.create(
            pipeline=cls.pipeline,
            name="Lead In",
            sort_order=1,
            probability=10,
        )
        cls.stage_proposal = PipelineStage.objects.create(
            pipeline=cls.pipeline,
            name="Proposal",
            sort_order=2,
            probability=60,
        )
        cls.stage_won = PipelineStage.objects.create(
            pipeline=cls.pipeline,
            name="Closed Won",
            sort_order=3,
            probability=100,
        )

        # 4. Campaign
        cls.campaign = Campaign.objects.create(
            company=cls.company,
            name="Diwali 2026 Growth Campaign",
            channel=Campaign.Channel.FACEBOOK,
            status=Campaign.Status.RUNNING,
            budget_total=Decimal("50000.00"),
            budget_spent=Decimal("15000.00"),
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    # ── TEST 1: Create Lead -> Lead appears in CRM list ──────────────────────
    def test_01_create_lead_appears_in_crm_list(self):
        lead, is_new = LeadIngestionGateway.ingest(
            source="manual",
            raw_payload={
                "name": "Rajesh Kumar",
                "mobile": "9876543210",
                "email": "rajesh@example.com",
                "company_name": "Kumar Enterprises",
            },
            company=self.company,
            actor=self.user,
        )
        self.assertTrue(is_new)
        self.assertEqual(lead.company, self.company)

        # Verify appearance in /crm/leads/
        response = self.client.get("/crm/leads/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Rajesh Kumar")
        self.assertContains(response, "Kumar Enterprises")

    # ── TEST 2: Import CSV -> Leads appear ───────────────────────────────────
    def test_02_bulk_csv_import_creates_leads(self):
        csv_content = (
            "name,mobile,email,company,city\n"
            "Anita Sharma,9876500001,anita@example.com,Sharma Trading,Mumbai\n"
            "Vikas Patel,9876500002,vikas@example.com,Patel & Sons,Ahmedabad\n"
        )
        csv_file = io.BytesIO(csv_content.encode("utf-8"))
        csv_file.name = "leads_batch.csv"

        response = self.client.post("/crm/leads/import/", {"file": csv_file}, follow=True)
        self.assertEqual(response.status_code, 200)

        # Confirm database records created
        self.assertTrue(Lead.objects.filter(mobile="9876500001", company=self.company).exists())
        self.assertTrue(Lead.objects.filter(mobile="9876500002", company=self.company).exists())

    # ── TEST 3 & 4: Public Lead Form Submit -> Lead Created with UTM & Attribution
    def test_03_04_public_form_creates_lead_with_utm_attribution(self):
        lead_form = LeadForm.objects.create(
            company=self.company,
            campaign=self.campaign,
            name="Special Offer Contact Form",
            slug="special-offer-diwali",
        )

        anon_client = Client()
        post_data = {
            "name": "Pooja Verma",
            "mobile": "9811223344",
            "email": "pooja@verma.org",
            "utm_source": "facebook",
            "utm_medium": "cpc",
            "utm_campaign": "diwali_promo",
            "consent": "on",
        }
        res = anon_client.post(f"/marketing/forms/{lead_form.slug}/", post_data)
        self.assertEqual(res.status_code, 200)

        # Verify lead exists with full attribution
        lead = Lead.objects.filter(mobile="9811223344", company=self.company).first()
        self.assertIsNotNone(lead)
        self.assertEqual(lead.name, "Pooja Verma")
        self.assertEqual(lead.source, "website")
        self.assertEqual(lead.campaign, self.campaign)
        self.assertEqual(lead.utm_source, "facebook")
        self.assertEqual(lead.utm_medium, "cpc")
        self.assertEqual(lead.utm_campaign, "diwali_promo")

    # ── TEST 5 & 6: Deduplication Preserves Existing History ──────────────────
    def test_05_06_deduplication_engine(self):
        lead1, is_new1 = LeadIngestionGateway.ingest(
            source="facebook",
            raw_payload={"name": "Duplicate Tester", "mobile": "9999988888", "email": "test@dup.com"},
            company=self.company,
        )
        self.assertTrue(is_new1)

        lead2, is_new2 = LeadIngestionGateway.ingest(
            source="google",
            raw_payload={"name": "Duplicate Tester", "mobile": "9999988888", "email": "test@dup.com", "city": "Jaipur"},
            company=self.company,
        )
        self.assertFalse(is_new2)
        self.assertEqual(lead1.pk, lead2.pk)
        self.assertEqual(lead2.city, "Jaipur")

    # ── TEST 7 & 8: Lead Conversion -> Customer Created & Appears in Customer 360
    def test_07_08_lead_conversion_to_customer_and_customer_360(self):
        lead = Lead.objects.create(
            name="Suresh Raina",
            mobile="9822334455",
            email="suresh@cricket.in",
            company=self.company,
            campaign=self.campaign,
            status="qualified",
        )
        customer = promote_lead_to_crm(lead)
        self.assertIsNotNone(customer)
        self.assertEqual(customer.company, self.company)
        lead.refresh_from_db()
        self.assertEqual(lead.crm_customer, customer)
        self.assertEqual(lead.status, "won")

        # Open Customer 360 page
        res = self.client.get(f"/crm/customer/{customer.pk}/360/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Suresh Raina")
        self.assertContains(res, "Complete customer timeline")

    # ── TEST 9, 10, 11: Deal Creation, Kanban & Stage Update ──────────────────
    def test_09_10_11_deal_creation_kanban_and_stage_update(self):
        user_c = User.objects.create_user(username="client_user_deal", mobile="9800112233")
        customer = CustomerProfile.objects.create(
            user=user_c,
            company=self.company,
            lifecycle_stage="lead",
        )

        deal = Deal.objects.create(
            customer=customer,
            pipeline=self.pipeline,
            stage=self.stage_lead_in,
            title="ERP Annual License",
            value=Decimal("75000.00"),
        )

        # Check in deals list
        res = self.client.get("/crm/deals/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "ERP Annual License")

        # Check in deals kanban
        res_kanban = self.client.get("/crm/deals/kanban/")
        self.assertEqual(res_kanban.status_code, 200)
        self.assertContains(res_kanban, "ERP Annual License")

        # Stage change to won
        deal.stage = self.stage_won
        deal.is_won = True
        deal.save()
        deal.refresh_from_db()
        self.assertTrue(deal.is_won)
        self.assertEqual(deal.stage, self.stage_won)

    # ── TEST 12: LeadConversion ROI Attribution ──────────────────────────────
    def test_12_campaign_roi_attribution(self):
        user_c = User.objects.create_user(username="roi_customer", mobile="9811002233")
        customer = CustomerProfile.objects.create(user=user_c, company=self.company)
        deal = Deal.objects.create(
            customer=customer,
            pipeline=self.pipeline,
            stage=self.stage_won,
            title="High Value Deal",
            value=Decimal("120000.00"),
            is_won=True,
        )
        conversion = LeadConversion.objects.create(
            customer=customer,
            deal=deal,
            campaign=self.campaign,
            revenue=deal.value,
        )
        self.assertEqual(conversion.campaign, self.campaign)
        self.assertEqual(conversion.revenue, Decimal("120000.00"))

        # Verify dashboard ROI metrics render
        res = self.client.get("/crm/dashboard/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, self.campaign.name)

    # ── TEST 13: RBAC & Tenant Isolation ─────────────────────────────────────
    def test_13_tenant_isolation_prevents_leakage(self):
        # Create lead in competitor company
        foreign_lead = Lead.objects.create(
            name="Confidential Rival Lead",
            mobile="9000000000",
            company=self.other_company,
        )

        # Current user (Acme Global ERP) should NEVER see competitor lead
        res = self.client.get("/crm/leads/")
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, "Confidential Rival Lead")

        # Cannot open competitor customer detail or 360
        foreign_customer = CustomerProfile.objects.create(
            user=self.other_user,
            company=self.other_company,
        )
        res_foreign = self.client.get(f"/crm/customer/{foreign_customer.pk}/360/")
        self.assertEqual(res_foreign.status_code, 403)
