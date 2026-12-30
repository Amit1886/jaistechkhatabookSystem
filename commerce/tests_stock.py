from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from commerce.models import Product

User = get_user_model()


class StockAndProductTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            username="stock_user_a",
            email="stock_a@example.com",
            password="Password@123",
        )
        self.user_b = User.objects.create_user(
            username="stock_user_b",
            email="stock_b@example.com",
            password="Password@123",
        )
        self.product_a = Product.objects.create(
            owner=self.user_a,
            name="Synthetic Widget A",
            price=Decimal("100.00"),
            purchase_price=Decimal("70.00"),
            stock=10,
            min_stock=5,
        )

    def test_stock_in_and_out_persistence(self):
        self.product_a.stock += 15
        self.product_a.save(update_fields=["stock"])
        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.stock, 25)

        self.product_a.stock -= 20
        self.product_a.save(update_fields=["stock"])
        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.stock, 5)

    def test_low_stock_threshold(self):
        self.product_a.stock = 3
        self.product_a.save(update_fields=["stock"])
        self.product_a.refresh_from_db()
        self.assertLessEqual(self.product_a.stock, self.product_a.min_stock)

    def test_owner_isolation(self):
        qs_b = Product.objects.filter(owner=self.user_b)
        self.assertFalse(qs_b.filter(id=self.product_a.id).exists())
