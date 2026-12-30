from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from core_settings.models import CompanySettings
from accounts.models import UserProfile
from leads.models import Lead

User = get_user_model()


class CRMDashboardRegressionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = CompanySettings.objects.create(company_name="Test CRM Company")
        cls.user = User.objects.create_user(
            username="crm_test_agent",
            email="agent@example.com",
            password="password123",
            first_name="Agent",
            last_name="Smith",
        )
        UserProfile.objects.create(user=cls.user, company=cls.company)

        # Unassigned lead (assigned_to = None)
        cls.unassigned_lead = Lead.objects.create(
            name="Unassigned Lead Alpha",
            mobile="9800000001",
            company=cls.company,
            assigned_to=None,
            status="new",
            source="manual",
            score=65,
        )

        # Assigned lead (assigned_to = cls.user)
        cls.assigned_lead = Lead.objects.create(
            name="Assigned Lead Beta",
            mobile="9800000002",
            company=cls.company,
            assigned_to=cls.user,
            status="hot",
            source="facebook",
            score=85,
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def test_dashboard_renders_with_unassigned_lead(self):
        response = self.client.get("/crm/dashboard/")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn("Unassigned Lead Alpha", content)
        self.assertIn("Unassigned", content)

    def test_dashboard_renders_assigned_lead_full_name(self):
        response = self.client.get("/crm/dashboard/")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn("Assigned Lead Beta", content)
        self.assertIn("Agent Smith", content)

    def test_dashboard_falls_back_to_username_when_full_name_empty(self):
        self.user.first_name = ""
        self.user.last_name = ""
        self.user.save()

        response = self.client.get("/crm/dashboard/")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn("crm_test_agent", content)

    def test_leads_unified_renders_with_smart_filters(self):
        response = self.client.get("/crm/leads/")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn("Lead Inbox", content)
        self.assertIn("Unassigned Lead Alpha", content)
        self.assertIn("Assigned Lead Beta", content)
        self.assertIn("Quick Views:", content)

    def test_customers_list_renders(self):
        response = self.client.get("/crm/customers/")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn("CRM Customers", content)
        self.assertIn("Quick Views:", content)

    def test_deals_list_renders(self):
        response = self.client.get("/crm/deals/")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn("CRM Deals", content)
        self.assertIn("Quick Views:", content)

