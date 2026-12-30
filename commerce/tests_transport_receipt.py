from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.test import TestCase

from commerce.models import DeliveryChallan, Order, Product, TransportReceipt
from khataapp.models import Party


class TransportReceiptBackendTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="tr_owner", email="tr_owner@example.com", password="pw")
        self.other = User.objects.create_user(username="tr_other", email="tr_other@example.com", password="pw")
        self.party = Party.objects.create(owner=self.owner, name="TR Customer", party_type="customer")
        self.other_party = Party.objects.create(owner=self.other, name="Other Customer", party_type="customer")
        self.product = Product.objects.create(owner=self.owner, name="TR Widget", sku="SKU-TR-1", price=Decimal("100.00"), stock=25)
        self.order = Order.objects.create(owner=self.owner, party=self.party, status="confirmed")
        self.challan = DeliveryChallan.objects.create(owner=self.owner, challan_number="DC-TR-1", party=self.party, sales_order=self.order)
        self.other_challan = DeliveryChallan.objects.create(owner=self.other, challan_number="DC-TR-2", party=self.other_party)

    def test_tenant_unique_receipt_number(self):
        TransportReceipt.objects.create(owner=self.owner, receipt_number="TR-001")
        TransportReceipt.objects.create(owner=self.other, receipt_number="TR-001")
        with self.assertRaises(IntegrityError):
            TransportReceipt.objects.create(owner=self.owner, receipt_number="TR-001")

    def test_lifecycle_and_safety_invariants(self):
        tr = TransportReceipt.objects.create(
            owner=self.owner,
            receipt_number="TR-010",
            challan=self.challan,
            party=self.party,
            sales_order=self.order,
            transporter_name="FastCargo",
            package_count=3,
            weight_kg=Decimal("12.500"),
            freight_amount=Decimal("450.00"),
            created_by=self.owner,
        )
        tr.issue(self.owner)
        self.assertEqual(tr.status, TransportReceipt.Status.ISSUED)
        self.assertEqual(tr.issued_by, self.owner)
        self.assertIsNotNone(tr.issued_at)
        self.assertEqual(self.product.stock, 25)  # No stock deduction

        # Repeated issue rejected
        with self.assertRaises(ValidationError):
            tr.issue(self.owner)

        # Cancel requires reason
        with self.assertRaises(ValidationError):
            tr.cancel(self.owner, "   ")

        tr.cancel(self.owner, "Vehicle breakdown")
        self.assertEqual(tr.status, TransportReceipt.Status.CANCELLED)
        self.assertEqual(tr.cancellation_reason, "Vehicle breakdown")
        self.assertEqual(tr.cancelled_by, self.owner)

        # Cancelled cannot be re-issued
        with self.assertRaises(ValidationError):
            tr.issue(self.owner)

    def test_cross_tenant_and_unauthorized_rejection(self):
        tr = TransportReceipt.objects.create(owner=self.owner, receipt_number="TR-020", challan=self.other_challan)
        with self.assertRaises(PermissionDenied):
            tr.issue(self.other)
        with self.assertRaises(ValidationError):
            tr.issue(self.owner)

    def test_frontend_views_and_tenant_isolation(self):
        from django.urls import reverse

        # Anonymous rejected
        self.assertEqual(self.client.get(reverse("commerce:transport_receipt_list")).status_code, 302)

        # Authorized create -> detail -> edit -> issue -> cancel
        self.client.force_login(self.owner)
        resp = self.client.post(
            reverse("commerce:transport_receipt_create"),
            {
                "receipt_number": "TR-FE-1",
                "challan": self.challan.id,
                "transporter_name": "FastCargo",
                "package_count": "2",
                "weight_kg": "5.000",
                "freight_amount": "200.00",
                "freight_paid_by": "consignor",
            },
        )
        self.assertEqual(resp.status_code, 302)
        tr = TransportReceipt.objects.get(owner=self.owner, receipt_number="TR-FE-1")
        self.assertEqual(self.client.get(reverse("commerce:transport_receipt_detail", args=[tr.id])).status_code, 200)
        self.assertEqual(self.client.get(reverse("commerce:transport_receipt_edit", args=[tr.id])).status_code, 200)
        print_resp = self.client.get(reverse("commerce:transport_receipt_print", args=[tr.id]))
        self.assertEqual(print_resp.status_code, 200)
        self.assertIn(b"TR-FE-1", print_resp.content)

        # Cross-tenant detail/edit/issue/print -> 404
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("commerce:transport_receipt_detail", args=[tr.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("commerce:transport_receipt_edit", args=[tr.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("commerce:transport_receipt_print", args=[tr.id])).status_code, 404)
        self.assertEqual(self.client.post(reverse("commerce:transport_receipt_issue", args=[tr.id])).status_code, 404)
