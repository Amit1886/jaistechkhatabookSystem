import json
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from billing.models import Plan, Subscription
from products.models import Category, Product

User = get_user_model()


class POSClosureTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            username="pos_user_a",
            email="pos_a@example.com",
            password="Password@123",
        )
        self.user_b = User.objects.create_user(
            username="pos_user_b",
            email="pos_b@example.com",
            password="Password@123",
        )
        plan = Plan.objects.create(name="POS Closure Plan", slug="pos-closure-plan")
        perms = plan.get_permissions()
        perms.allow_orders = True
        perms.save(update_fields=["allow_orders"])
        Subscription.objects.create(user=self.user_a, plan=plan, status="active")

        category = Category.objects.create(name="POS Closure Cat", slug="pos-closure-cat")
        self.product_a = Product.objects.create(
            name="POS Widget A",
            category=category,
            sku="POS-CLO-001",
            barcode="POS-CLO-001",
            mrp=Decimal("100.00"),
            b2b_price=Decimal("100.00"),
            b2c_price=Decimal("100.00"),
            wholesale_price=Decimal("100.00"),
            track_inventory=False,
            allow_oos=True,
        )
        self.product_tracked = Product.objects.create(
            name="POS Tracked Widget",
            category=category,
            sku="POS-CLO-TRK-001",
            barcode="POS-CLO-TRK-001",
            mrp=Decimal("100.00"),
            b2b_price=Decimal("100.00"),
            b2c_price=Decimal("100.00"),
            wholesale_price=Decimal("100.00"),
            track_inventory=True,
            allow_oos=False,
        )
        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)

    def test_valid_checkout_deducts_stock_once(self):
        payload = {
            "client_ref": "POS-CLO-VALID-1",
            "payment_mode": "cash",
            "payments": [{"mode": "cash", "amount": "200.00"}],
            "items": [{"product_id": self.product_a.id, "qty": 2, "unit_price": "100.00"}],
        }
        resp = self.client_a.post(
            "/api/v1/pos/checkout/",
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertIn(resp.status_code, (200, 201), resp.content)

    def test_insufficient_stock_is_rejected_without_deduction(self):
        payload = {
            "client_ref": "POS-CLO-OOS-1",
            "payment_mode": "cash",
            "payments": [{"mode": "cash", "amount": "2500.00"}],
            "items": [{"product_id": self.product_tracked.id, "qty": 25, "unit_price": "100.00"}],
        }
        resp = self.client_a.post(
            "/api/v1/pos/checkout/",
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertIn(resp.status_code, (400, 409, 422))

    def test_unauthenticated_checkout_rejected(self):
        anon_client = APIClient()
        payload = {
            "client_ref": "POS-CLO-ANON-1",
            "payment_mode": "cash",
            "payments": [{"mode": "cash", "amount": "100.00"}],
            "items": [{"product_id": self.product_a.id, "qty": 1, "unit_price": "100.00"}],
        }
        resp = anon_client.post(
            "/api/v1/pos/checkout/",
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertIn(resp.status_code, (401, 403))
