from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from commerce.models import Order, Product, Quotation, SalesVoucher
from khataapp.models import Party


class ConsecutiveEntryUATTests(TestCase):
    def test_consecutive_quotation_order_and_voucher_prg(self):
        User = get_user_model()
        u = User.objects.create_superuser(username="consec_user", email="consec@example.com", password="Password@123")
        party_a = Party.objects.create(owner=u, name="Customer A", party_type="customer")
        party_b = Party.objects.create(owner=u, name="Customer B", party_type="customer")
        prod_a = Product.objects.create(owner=u, name="Item A", sku="SKU-CONSEC-A", price=Decimal("5000.00"))
        prod_b = Product.objects.create(owner=u, name="Item B", sku="SKU-CONSEC-B", price=Decimal("2000.00"))

        c = Client()
        c.force_login(u)

        # A. Quotation: 2 consecutive saves
        r_q1 = c.post(
            reverse("commerce:quotation_create"),
            {"party": party_a.id, "product[]": [prod_a.id], "qty[]": ["1"], "price[]": ["5000.00"]},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(r_q1.status_code, 302)
        self.assertIn("/commerce/quotations/create/?saved=1&saved_id=", r_q1["Location"])

        r_q2 = c.post(
            reverse("commerce:quotation_create"),
            {"party": party_b.id, "product[]": [prod_b.id], "qty[]": ["1"], "price[]": ["2000.00"]},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(r_q2.status_code, 302)
        self.assertIn("/commerce/quotations/create/?saved=1&saved_id=", r_q2["Location"])
        self.assertEqual(Quotation.objects.filter(party__in=[party_a, party_b]).count(), 2)

        # B. Order: 2 consecutive saves
        r_o1 = c.post(
            reverse("commerce:order_create"),
            {"party": party_a.id, "order_type": "SALE", "product[]": [prod_a.id], "qty[]": ["1"], "price[]": ["5000.00"]},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(r_o1.status_code, 302)
        self.assertIn("/commerce/orders/new/?saved=1&saved_id=", r_o1["Location"])

        r_o2 = c.post(
            reverse("commerce:order_create"),
            {"party": party_b.id, "order_type": "SALE", "product[]": [prod_b.id], "qty[]": ["1"], "price[]": ["2000.00"]},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(r_o2.status_code, 302)
        self.assertIn("/commerce/orders/new/?saved=1&saved_id=", r_o2["Location"])
        self.assertEqual(Order.objects.filter(owner=u, party__in=[party_a, party_b]).count(), 2)

        # C. Sales Voucher: 2 consecutive saves
        r_v1 = c.post(
            reverse("commerce:sales_voucher_create"),
            {
                "party": party_a.id,
                "date": "2026-12-14",
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                "items-0-product": prod_a.id,
                "items-0-qty": "1",
                "items-0-rate": "5000.00",
                "items-0-gst_rate": "0",
            },
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(
            r_v1.status_code,
            302,
            f"voucher_form.errors={r_v1.context.get('voucher_form').errors if r_v1.context else None}, formset.errors={r_v1.context.get('formset').errors if r_v1.context else None}, non_form={r_v1.context.get('formset').non_form_errors() if r_v1.context else None}",
        )
        self.assertIn("/commerce/sales/voucher/create/?saved=1&saved_id=", r_v1["Location"])

        r_v2 = c.post(
            reverse("commerce:sales_voucher_create"),
            {
                "party": party_b.id,
                "date": "2026-12-14",
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "1000",
                "items-0-product": prod_b.id,
                "items-0-qty": "1",
                "items-0-rate": "2000.00",
                "items-0-gst_rate": "0",
            },
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(r_v2.status_code, 302)
        self.assertIn("/commerce/sales/voucher/create/?saved=1&saved_id=", r_v2["Location"])
        self.assertEqual(SalesVoucher.objects.filter(party__in=[party_a, party_b]).count(), 2)
