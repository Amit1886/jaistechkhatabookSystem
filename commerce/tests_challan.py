from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.utils import timezone
from billing.models import Plan, Subscription
from commerce.models import DeliveryChallan
from khataapp.models import Party

User = get_user_model()


class DeliveryChallanRegressionTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            username="dc_user_a",
            email="dc_a@example.com",
            password="Password@123",
        )
        self.user_b = User.objects.create_user(
            username="dc_user_b",
            email="dc_b@example.com",
            password="Password@123",
        )
        plan = Plan.objects.create(name="DC Test Plan", slug="dc-test-plan")
        Subscription.objects.create(user=self.user_a, plan=plan, status="active")
        self.party_a = Party.objects.create(
            owner=self.user_a,
            name="Challan Party A",
            party_type="customer",
        )
        self.challan_a = DeliveryChallan.objects.create(
            owner=self.user_a,
            party=self.party_a,
            challan_number="DC-SYN-001",
            challan_date=timezone.localdate(),
            status="draft",
        )

    def test_challan_list_renders_and_persists(self):
        client_a = Client()
        client_a.force_login(self.user_a)
        resp = client_a.get("/commerce/challans/")
        self.assertIn(resp.status_code, (200, 302))
        if resp.status_code == 200:
            self.assertContains(resp, "DC-SYN-001")

    def test_cross_owner_challan_detail_isolated(self):
        client_b = Client()
        client_b.force_login(self.user_b)
        resp = client_b.get(f"/commerce/challans/{self.challan_a.id}/")
        self.assertIn(resp.status_code, (302, 403, 404))


    def test_duplicate_challan_number_does_not_create_duplicate(self):
        client_a = Client()
        client_a.force_login(self.user_a)
        payload = {
            "challan_number": "DC-SYN-001",
            "party": str(self.party_a.id),
            "vehicle_number": "MH-12-NEW",
        }
        client_a.post("/commerce/challans/create/", payload)
        self.assertEqual(
            DeliveryChallan.objects.filter(owner=self.user_a, challan_number="DC-SYN-001").count(),
            1,
        )


    def test_challan_pdf_returns_valid_pdf(self):
        client_a = Client()
        client_a.force_login(self.user_a)
        resp = client_a.get(f"/commerce/challans/{self.challan_a.id}/print/?format=pdf")
        self.assertIn(resp.status_code, (200, 302))
        if resp.status_code == 200:
            self.assertEqual(resp["Content-Type"], "application/pdf")
            self.assertTrue(resp.content.startswith(b"%PDF-"))

    def test_cross_company_user_cannot_print_or_download_challan(self):
        client_b = Client()
        client_b.force_login(self.user_b)
        for suffix in ["", "?format=pdf"]:
            resp = client_b.get(f"/commerce/challans/{self.challan_a.id}/print/{suffix}")
            self.assertIn(resp.status_code, (302, 403, 404))
