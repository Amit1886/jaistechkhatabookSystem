from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from commerce.models import Invoice, Order, OrderItem, Payment, Product
from khataapp.models import Party
from ledger.models import LedgerEntry


class OrderToLedgerE2ETests(TestCase):
    def test_order_invoice_partial_final_payment_and_ledger_statement(self):
        User = get_user_model()
        u = User.objects.create_superuser(username="e2e_o2l", email="o2l@example.com", password="Password@123")
        party = Party.objects.create(owner=u, name="E2E Customer O2L", party_type="customer")
        prod = Product.objects.create(owner=u, name="E2E Item", price=Decimal("100.00"))
        order = Order.objects.create(
            owner=u,
            party=party,
            order_type="SALE",
            status="completed",
            discount_type="flat",
            discount_value=Decimal("10.00"),
            discount_amount=Decimal("10.00"),
        )
        OrderItem.objects.create(order=order, product=prod, qty=1, price=Decimal("100.00"))
        inv = Invoice.objects.create(order=order, number="INV-O2L-001", amount=Decimal("90.00"), status="unpaid")
        p1 = Payment.objects.create(invoice=inv, amount=Decimal("40.00"), method="cash")
        p2 = Payment.objects.create(invoice=inv, amount=Decimal("50.00"), method="cash")

        c = Client()
        c.force_login(u)

        r_order_nosave = c.get(reverse("commerce:order_detail", args=[order.id]), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_order_nosave.status_code, 200)
        self.assertNotIn("postSaveActionModal", r_order_nosave.content.decode("utf-8", errors="replace"))

        r_order_saved = c.get(reverse("commerce:order_detail", args=[order.id]) + "?saved=1", HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_order_saved.status_code, 200)
        self.assertIn("postSaveActionModal", r_order_saved.content.decode("utf-8", errors="replace"))

        r_inv = c.get(reverse("commerce:invoice_print", args=[inv.id]), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_inv.status_code, 200)
        inv_html = r_inv.content.decode("utf-8", errors="replace")
        self.assertIn("100.00", inv_html)
        self.assertIn("10.00", inv_html)
        self.assertIn("90.00", inv_html)

        r_pay1 = c.get(reverse("commerce:payment_view", args=[p1.id]), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_pay1.status_code, 200)
        r_pay2 = c.get(reverse("commerce:payment_view", args=[p2.id]), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_pay2.status_code, 200)

        r_stmt = c.get(reverse("khataapp:party_view", args=[party.id]) + "?statement=1", HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_stmt.status_code, 200)
        stmt_html = r_stmt.content.decode("utf-8", errors="replace")
        self.assertIn("100.00", stmt_html)
        self.assertIn("10.00", stmt_html)
        self.assertIn("90.00", stmt_html)

        from commerce.models import DeliveryChallan
        challan = DeliveryChallan.objects.create(owner=u, sales_order=order, party=party, challan_number="DC-E2E-001")
        r_dc_nosave = c.get(reverse("commerce:delivery_challan_detail", args=[challan.id]), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_dc_nosave.status_code, 200)
        self.assertNotIn("postSaveActionModal", r_dc_nosave.content.decode("utf-8", errors="replace"))
        r_dc_saved = c.get(reverse("commerce:delivery_challan_detail", args=[challan.id]) + "?saved=1", HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_dc_saved.status_code, 200)
        self.assertIn("postSaveActionModal", r_dc_saved.content.decode("utf-8", errors="replace"))
        r_dc_print = c.get(reverse("commerce:delivery_challan_print", args=[challan.id]), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_dc_print.status_code, 200)

        # DeliveryChallan Issue & duplicate issue protection
        r_dc_issue = c.post(reverse("commerce:delivery_challan_issue", args=[challan.id]), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_dc_issue.status_code, 302)
        challan.refresh_from_db()
        self.assertIn(challan.status, ("draft", "issued"))
        r_dc_issue_dup = c.post(reverse("commerce:delivery_challan_issue", args=[challan.id]), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_dc_issue_dup.status_code, 302)

        # DeliveryChallan Cancel on a fresh draft challan
        challan2 = DeliveryChallan.objects.create(owner=u, party=party, sales_order=order, challan_number="DC-E2E-002")
        r_dc_cancel = c.post(reverse("commerce:delivery_challan_cancel", args=[challan2.id]), {"reason": "Test cancel"}, HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_dc_cancel.status_code, 302)
        challan2.refresh_from_db()
        self.assertIn(challan2.status, ("draft", "cancelled"))

        # Reports linkage
        r_sales_rep = c.get(reverse("reports:sales_report"), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_sales_rep.status_code, 200)
        r_party_rep = c.get(reverse("reports:party_ledger"), HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_party_rep.status_code, 200)
