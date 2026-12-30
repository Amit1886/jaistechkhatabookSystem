from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class CentralFinancialHubViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="financial-hub@example.test",
            username="financial-hub-test",
            mobile="9000004321",
            password="test-password-not-a-real-secret",
        )

    def test_authenticated_user_sees_existing_wallet_in_financial_hub(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("billing:wallet_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Billentra Financial Hub")
        self.assertContains(response, "Financial &amp; Payments Hub")
        self.assertContains(response, "Available Wallet Balance")
        self.assertContains(response, "Quick actions")
        self.assertContains(response, "Transaction History")
        self.assertContains(response, 'data-bs-target="#addMoneyModal"')
        self.assertContains(response, reverse("billing:wallet_statement_export"))

    def test_wallet_dashboard_requires_authentication(self):
        response = self.client.get(reverse("billing:wallet_dashboard"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])
