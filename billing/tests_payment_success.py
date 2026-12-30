from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from billing.models import BillingInvoice, Plan, Subscription


class PaymentSuccessVerificationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="bill_u1", email="bill_u1@example.com", password="StrongPassword!1"
        )
        self.other_user = User.objects.create_user(
            username="bill_u2", email="bill_u2@example.com", password="StrongPassword!1"
        )
        self.plan = Plan.objects.create(name="Pro Plan 1433", price=Decimal("999.00"), active=True)
        self.client = Client()
        self.client.force_login(self.user)

    def test_paid_invoice_with_matching_id_shows_success(self):
        inv = BillingInvoice.objects.create(
            user=self.user, plan=self.plan, amount=Decimal("999.00"), paid=True, status="paid"
        )
        resp = self.client.get(f"/billing/payment-success/{self.plan.id}/?invoice_id={inv.id}")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("Payment Successful", html)
        self.assertIn("paymentConfirmedModal", html)
        self.assertIn(reverse("billing:dashboard"), html)

    def test_pending_invoice_with_active_subscription_shows_pending(self):
        Subscription.objects.create(user=self.user, plan=self.plan, status="active")
        inv = BillingInvoice.objects.create(
            user=self.user, plan=self.plan, amount=Decimal("999.00"), paid=False, status="pending"
        )
        resp = self.client.get(f"/billing/payment-success/{self.plan.id}/?invoice_id={inv.id}")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("Payment Processing", html)
        self.assertNotIn("paymentConfirmedModal", html)

    def test_failed_invoice_shows_failed(self):
        inv = BillingInvoice.objects.create(
            user=self.user, plan=self.plan, amount=Decimal("999.00"), paid=False, status="failed"
        )
        resp = self.client.get(f"/billing/payment-success/{self.plan.id}/?invoice_id={inv.id}")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("Payment Failed", html)
        self.assertNotIn("paymentConfirmedModal", html)

    def test_missing_invoice_id_shows_neutral_unavailable_state(self):
        BillingInvoice.objects.create(
            user=self.user, plan=self.plan, amount=Decimal("999.00"), paid=True, status="paid"
        )
        resp = self.client.get(f"/billing/payment-success/{self.plan.id}/")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("Payment Record Unavailable", html)
        self.assertNotIn("Payment Successful", html)
        self.assertNotIn("paymentConfirmedModal", html)

    def test_foreign_or_invalid_invoice_id_shows_invalid_state(self):
        other_inv = BillingInvoice.objects.create(
            user=self.other_user, plan=self.plan, amount=Decimal("999.00"), paid=True, status="paid"
        )
        for url in (
            f"/billing/payment-success/{self.plan.id}/?invoice_id={other_inv.id}",
            f"/billing/payment-success/{self.plan.id}/?invoice_id=abc",
            f"/billing/payment-success/{self.plan.id}/?invoice_id=999999",
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            html = resp.content.decode("utf-8")
            self.assertIn("Payment Record Unavailable", html)
            self.assertNotIn("paymentConfirmedModal", html)

    def test_get_does_not_mutate_subscription_or_invoice(self):
        inv = BillingInvoice.objects.create(
            user=self.user, plan=self.plan, amount=Decimal("999.00"), paid=False, status="pending"
        )
        self.client.get(f"/billing/payment-success/{self.plan.id}/?invoice_id={inv.id}")
        inv.refresh_from_db()
        self.assertFalse(inv.paid)
        self.assertEqual(Subscription.objects.filter(user=self.user).count(), 0)

    def test_wrong_plan_association_shows_invalid_state(self):
        other_plan = Plan.objects.create(name="Basic Plan 1434", price=Decimal("499.00"), active=True)
        inv = BillingInvoice.objects.create(
            user=self.user, plan=other_plan, amount=Decimal("499.00"), paid=True, status="paid"
        )
        resp = self.client.get(f"/billing/payment-success/{self.plan.id}/?invoice_id={inv.id}")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("Payment Record Unavailable", html)
        self.assertNotIn("paymentConfirmedModal", html)

    def test_old_paid_invoice_does_not_validate_new_pending_attempt(self):
        BillingInvoice.objects.create(
            user=self.user, plan=self.plan, amount=Decimal("999.00"), paid=True, status="paid"
        )
        pending_inv = BillingInvoice.objects.create(
            user=self.user, plan=self.plan, amount=Decimal("999.00"), paid=False, status="pending"
        )
        resp = self.client.get(f"/billing/payment-success/{self.plan.id}/?invoice_id={pending_inv.id}")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("Payment Processing", html)
        self.assertNotIn("Payment Successful", html)
        self.assertNotIn("paymentConfirmedModal", html)
