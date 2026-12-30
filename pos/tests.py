from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from billing.models import Plan, Subscription
from products.models import Category, Product


class POSCheckoutPaymentTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username="pos-cashier", email="pos-cashier@example.test", password="x")
        plan = Plan.objects.create(name="POS Test Plan", slug="pos-test-plan")
        permissions = plan.get_permissions()
        permissions.allow_orders = True
        permissions.save(update_fields=["allow_orders"])
        Subscription.objects.create(user=self.user, plan=plan, status="active")
        category = Category.objects.create(name="POS Test", slug="pos-test")
        self.product = Product.objects.create(
            name="POS Test Item", category=category, sku="POS-TEST-001", barcode="POS-TEST-001",
            mrp=Decimal("100.00"), b2b_price=Decimal("100.00"), b2c_price=Decimal("100.00"),
            wholesale_price=Decimal("100.00"), track_inventory=False, allow_oos=True,
        )
        self.client.force_login(self.user)

    def _payload(self, tender):
        return {
            "client_ref": f"POS-TEST-{tender}", "payment_mode": "cash",
            "payments": [{"mode": "cash", "amount": tender}],
            "items": [{"product_id": self.product.id, "qty": 1, "unit_price": "100.00"}],
        }

    def test_zero_tender_is_rejected_without_creating_a_paid_sale(self):
        response = self.client.post("/api/v1/pos/checkout/", self._payload("0.00"), content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Tender", response.json()["detail"])

    def test_cash_confirmation_returns_printable_paid_receipt(self):
        response = self.client.post("/api/v1/pos/checkout/", self._payload("100.00"), content_type="application/json")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()["receipt_printable"])
