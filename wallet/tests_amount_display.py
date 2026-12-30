from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from wallet.models import Wallet, WalletRechargeOrder, WalletTransaction


class WalletAmountDisplayTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="wal_1453_u1", email="wal_1453_u1@example.com", password="StrongPassword!1"
        )
        self.wallet = Wallet.objects.create(user=self.user, balance_paise=20000)
        self.client = Client()
        self.client.force_login(self.user)

    def test_transaction_and_recharge_order_rupee_properties(self):
        tx = WalletTransaction.objects.create(
            wallet=self.wallet,
            entry_type=WalletTransaction.EntryType.CREDIT,
            amount_paise=20000,
            balance_before_paise=0,
            balance_after_paise=20000,
            service_code="wallet_recharge",
            source="test",
            description="Test ₹200 recharge",
        )
        self.assertEqual(tx.amount_rupees, Decimal("200.00"))

        order = WalletRechargeOrder.objects.create(
            order_number="ORD-1453-TEST",
            user=self.user,
            wallet=self.wallet,
            base_amount_paise=20000,
            tax_amount_paise=3600,
            total_amount_paise=23600,
        )
        self.assertEqual(order.base_amount_rupees, Decimal("200.00"))
        self.assertEqual(order.tax_amount_rupees, Decimal("36.00"))
        self.assertEqual(order.total_amount_rupees, Decimal("236.00"))

    def test_central_dashboard_renders_rupees_not_paise(self):
        WalletTransaction.objects.create(
            wallet=self.wallet,
            entry_type=WalletTransaction.EntryType.CREDIT,
            amount_paise=20000,
            balance_before_paise=0,
            balance_after_paise=20000,
            service_code="wallet_recharge",
            source="test",
            description="Test ₹200 recharge",
        )
        WalletRechargeOrder.objects.create(
            order_number="ORD-1455-HTML",
            user=self.user,
            wallet=self.wallet,
            base_amount_paise=20000,
            tax_amount_paise=3600,
            total_amount_paise=23600,
        )
        resp = self.client.get(reverse("billing:wallet_dashboard"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("+₹200.00", html)
        self.assertIn("₹36.00", html)
        self.assertIn("₹236.00", html)
        self.assertNotIn("+₹20000.00", html)
        self.assertNotIn("₹20000.00", html)
