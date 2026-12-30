from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from crm.models import CustomerProfile, Deal, Pipeline, PipelineStage
from core_settings.models import CompanySettings
from accounts.models import UserProfile

User = get_user_model()


class Batch1AcceptanceTests(TestCase):
    def setUp(self):
        self.company1 = CompanySettings.objects.create(company_name="Company One")
        self.company2 = CompanySettings.objects.create(company_name="Company Two")

        self.user1 = User.objects.create_user(
            username="crm_user1", email="crm_user1@example.com", password="password123"
        )
        UserProfile.objects.create(user=self.user1, company=self.company1)

        self.user2 = User.objects.create_user(
            username="crm_user2", email="crm_user2@example.com", password="password123"
        )
        UserProfile.objects.create(user=self.user2, company=self.company2)

        # Create 60 customers for company1 (to test pagination > 25)
        for i in range(60):
            u = User.objects.create_user(
                username=f"cust_test_{i}", email=f"cust_test_{i}@example.com"
            )
            CustomerProfile.objects.create(
                user=u, company=self.company1, lifecycle_stage="lead" if i % 2 == 0 else "customer"
            )

        # Create 5 customers for company2 (tenant isolation test)
        for i in range(5):
            u2 = User.objects.create_user(
                username=f"cust_co2_{i}", email=f"cust_co2_{i}@example.com"
            )
            CustomerProfile.objects.create(user=u2, company=self.company2)

        # Create Pipeline and Deals
        self.pipeline = Pipeline.objects.create(name="Sales Pipe", company=self.company1)
        self.stage = PipelineStage.objects.create(pipeline=self.pipeline, name="Qualified", sort_order=1)
        c1 = CustomerProfile.objects.filter(company=self.company1).first()
        for i in range(35):
            Deal.objects.create(
                title=f"Deal {i}", customer=c1, pipeline=self.pipeline, stage=self.stage, value=1000 * (i + 1), company=self.company1
            )

    def test_invoice_and_order_url_reversals(self):
        """Verify URL resolution for invoice_view and order_detail."""
        inv_url = reverse("commerce:invoice_view", args=[42])
        ord_url = reverse("commerce:order_detail", args=[99])
        self.assertEqual(inv_url, "/commerce/invoices/42/")
        self.assertEqual(ord_url, "/commerce/orders/99/")

    def test_customer_list_pagination_first_page(self):
        self.client.force_login(self.user1)
        response = self.client.get("/crm/customers/?page=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["customers"]), 25)
        self.assertEqual(response.context["total_count"], 60)
        self.assertTrue(response.context["page_obj"].has_next())
        self.assertFalse(response.context["page_obj"].has_previous())

    def test_customer_list_pagination_middle_page(self):
        self.client.force_login(self.user1)
        response = self.client.get("/crm/customers/?page=2")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["customers"]), 25)
        self.assertTrue(response.context["page_obj"].has_next())
        self.assertTrue(response.context["page_obj"].has_previous())

    def test_customer_list_pagination_last_page(self):
        self.client.force_login(self.user1)
        response = self.client.get("/crm/customers/?page=3")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["customers"]), 10)
        self.assertFalse(response.context["page_obj"].has_next())
        self.assertTrue(response.context["page_obj"].has_previous())

    def test_customer_list_pagination_invalid_page_handles_gracefully(self):
        self.client.force_login(self.user1)
        # Invalid / out of range should return last or first page safely via get_page
        response = self.client.get("/crm/customers/?page=9999")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].number, 3)

        response2 = self.client.get("/crm/customers/?page=invalid_string")
        self.assertEqual(response2.status_code, 200)
        self.assertEqual(response2.context["page_obj"].number, 1)

    def test_customer_list_pagination_preserves_filter_params(self):
        self.client.force_login(self.user1)
        response = self.client.get("/crm/customers/?stage=lead&q=cust_test&page=2")
        self.assertEqual(response.status_code, 200)
        extra_query = response.context["extra_query"]
        self.assertIn("stage=lead", extra_query)
        self.assertIn("q=cust_test", extra_query)
        self.assertNotIn("page=", extra_query)

    def test_deal_list_pagination_and_query_preservation(self):
        self.client.force_login(self.user1)
        response = self.client.get("/crm/deals/?page=1&pipeline=" + str(self.pipeline.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["deals"]), 25)
        self.assertEqual(response.context["total_count"], 35)
        self.assertTrue(response.context["page_obj"].has_next())

        # Page 2
        response2 = self.client.get("/crm/deals/?page=2&pipeline=" + str(self.pipeline.id))
        self.assertEqual(len(response2.context["deals"]), 10)
        self.assertIn(f"pipeline={self.pipeline.id}", response2.context["extra_query"])

    def test_tenant_isolation_unauthorized_records_excluded(self):
        self.client.force_login(self.user2)
        response = self.client.get("/crm/customers/")
        self.assertEqual(response.context["total_count"], 5)
        self.assertEqual(len(response.context["customers"]), 5)
