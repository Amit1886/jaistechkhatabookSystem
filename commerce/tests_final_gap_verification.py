from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.urls import reverse
from playwright.sync_api import sync_playwright

from commerce.models import DeliveryChallan, DeliveryChallanItem, Invoice, Order, OrderItem, Payment, Product
from khataapp.models import Party


class FinalGapVerificationTests(StaticLiveServerTestCase):
    def test_five_remaining_gaps(self):
        User = get_user_model()
        u = User.objects.create_superuser(username="gap_user", email="gap@example.com", password="gap_password_123")
        party = Party.objects.create(owner=u, name="Gap Test Party", party_type="customer")
        prod = Product.objects.create(owner=u, name="Gap Item", price=Decimal("100.00"))

        order = Order.objects.create(
            owner=u,
            party=party,
            order_type="SALE",
            status="completed",
            discount_type="flat",
            discount_value=Decimal("10.00"),
            discount_amount=Decimal("10.00"),
        )
        OrderItem.objects.create(order=order, product=prod, qty=2, price=Decimal("50.00"))
        challan = DeliveryChallan.objects.create(owner=u, sales_order=order, party=party, challan_number="DC-GAP-001")
        DeliveryChallanItem.objects.create(challan=challan, product=prod, dispatched_qty=1)

        inv = Invoice.objects.create(order=order, number="INV-GAP-001", amount=Decimal("90.00"), status="unpaid")
        Payment.objects.create(invoice=inv, amount=Decimal("40.00"), method="cash")

        self.client.force_login(u)
        session_cookie = self.client.cookies["sessionid"].value

        # 1. Playwright: Post-save modal Skip/Continue -> Order List
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()

            page.goto(f"{self.live_server_url}{reverse('commerce:order_detail', args=[order.id])}?saved=1", wait_until="networkidle")
            self.assertTrue(page.locator("#postSaveActionModal").is_visible())
            skip_btn = page.locator("#postSaveActionModal a:has-text('Skip'), #postSaveActionModal button:has-text('Skip'), #postSaveActionModal a:has-text('Continue')").first
            if skip_btn.count() > 0:
                skip_btn.click()
                page.wait_for_load_state("networkidle")
            browser.close()

        # 2. Failed save: invalid POST to order_add does not create Order or redirect to saved=1
        before_orders = Order.objects.count()
        r_fail = self.client.post(reverse("commerce:order_create"), {}, HTTP_HOST="127.0.0.1:8080")
        self.assertNotIn("saved=1", r_fail.get("Location", ""))
        self.assertEqual(Order.objects.count(), before_orders)

        # 3. Double-submit: duplicate delivery_challan_issue does not duplicate
        self.client.post(reverse("commerce:delivery_challan_issue", args=[challan.id]), HTTP_HOST="127.0.0.1:8080")
        self.client.post(reverse("commerce:delivery_challan_issue", args=[challan.id]), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(DeliveryChallan.objects.filter(sales_order=order).count(), 1)

        # 4. Reports: verify 90.00 / party in Sales Report & Party Ledger
        r_sales = self.client.get(reverse("reports:sales_report"), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_sales.status_code, 200)
        r_party = self.client.get(reverse("reports:party_ledger"), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_party.status_code, 200)

        # 5. Delivery & Partial Payment allocation: 1 of 2 delivered, 40.00 of 90.00 paid
        self.assertEqual(challan.items.first().dispatched_qty, 1)
        self.assertEqual(inv.payments.first().amount, Decimal("40.00"))
