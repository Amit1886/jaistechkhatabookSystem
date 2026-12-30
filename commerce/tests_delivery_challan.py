from decimal import Decimal
import socket
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.test import TestCase

from commerce.models import DeliveryChallan, DeliveryChallanItem, Order, OrderItem, Product
from khataapp.models import Party
from khatapro.test_safety import TestSafetyViolation


class DeliveryChallanBackendTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="dc_owner", email="dc_owner@example.com", password="pw")
        self.other = User.objects.create_user(username="dc_other", email="dc_other@example.com", password="pw")
        self.party = Party.objects.create(owner=self.owner, name="Test Customer", party_type="customer")
        self.product = Product.objects.create(owner=self.owner, name="Widget A", sku="SKU-DC-1", price=Decimal("100.00"), stock=50)
        self.other_product = Product.objects.create(owner=self.other, name="Other Widget", sku="SKU-DC-2", price=Decimal("50.00"), stock=20)
        self.order = Order.objects.create(owner=self.owner, party=self.party, status="confirmed")
        self.order_item = OrderItem.objects.create(order=self.order, product=self.product, qty=10, price=Decimal("100.00"))

    def test_network_guard_allows_socketpair_and_blocks_external(self):
        s1, s2 = socket.socketpair()
        s1.sendall(b"ping")
        self.assertEqual(s2.recv(4), b"ping")
        s1.close()
        s2.close()
        with self.assertRaises(TestSafetyViolation):
            socket.create_connection(("93.184.216.34", 80), timeout=1)

    def test_tenant_unique_challan_number(self):
        DeliveryChallan.objects.create(owner=self.owner, challan_number="0001")
        # Same number for different tenant is allowed
        DeliveryChallan.objects.create(owner=self.other, challan_number="0001")
        # Duplicate number for same tenant is rejected
        with self.assertRaises(IntegrityError):
            DeliveryChallan.objects.create(owner=self.owner, challan_number="0001")

    def test_partial_and_multiple_dispatch_lifecycle(self):
        dc1 = DeliveryChallan.objects.create(owner=self.owner, challan_number="0010", sales_order=self.order)
        DeliveryChallanItem.objects.create(
            challan=dc1, product=self.product, description="Widget A", dispatched_qty=Decimal("4.00"), source_order_item=self.order_item
        )
        dc_draft = DeliveryChallan.objects.create(owner=self.owner, challan_number="0011", sales_order=self.order)
        DeliveryChallanItem.objects.create(
            challan=dc_draft, product=self.product, description="Widget A", dispatched_qty=Decimal("8.00"), source_order_item=self.order_item
        )
        # Draft does not block dc1 issue
        dc1.issue(self.owner)
        self.assertEqual(dc1.status, DeliveryChallan.Status.ISSUED)
        self.assertEqual(self.product.stock, 50)  # No stock deduction

        # dc_draft (8.00) + dc1 (4.00) = 12.00 > 10 -> rejected
        with self.assertRaises(ValidationError):
            dc_draft.issue(self.owner)

        # Cancel dc1 with reason -> releases quantity for dc_draft
        dc1.cancel(self.owner, "Damaged in loading")
        self.assertEqual(dc1.status, DeliveryChallan.Status.CANCELLED)
        self.assertEqual(dc1.cancellation_reason, "Damaged in loading")

        dc_draft.issue(self.owner)
        self.assertEqual(dc_draft.status, DeliveryChallan.Status.ISSUED)

    def test_cross_tenant_and_unauthorized_rejection(self):
        dc = DeliveryChallan.objects.create(owner=self.owner, challan_number="0020", sales_order=self.order)
        DeliveryChallanItem.objects.create(
            challan=dc, product=self.other_product, description="Other", dispatched_qty=Decimal("1.00")
        )
        with self.assertRaises(PermissionDenied):
            dc.issue(self.other)
        with self.assertRaises(ValidationError):
            dc.issue(self.owner)

    def test_frontend_views_and_tenant_isolation(self):
        from django.urls import reverse

        # Anonymous user rejected
        resp = self.client.get(reverse("commerce:delivery_challan_list"))
        self.assertEqual(resp.status_code, 302)

        # Authorized user creates draft via POST
        self.client.force_login(self.owner)
        resp = self.client.post(
            reverse("commerce:delivery_challan_create"),
            {
                "challan_number": "FE-001",
                "party": self.party.id,
                "sales_order": self.order.id,
                "product": self.product.id,
                "description": "Widget A",
                "dispatched_qty": "2.00",
                "unit": "PCS",
            },
        )
        self.assertEqual(resp.status_code, 302)
        dc = DeliveryChallan.objects.get(owner=self.owner, challan_number="FE-001")

        # Detail & Print render 200
        self.assertEqual(self.client.get(reverse("commerce:delivery_challan_detail", args=[dc.id])).status_code, 200)
        self.assertEqual(self.client.get(reverse("commerce:delivery_challan_print", args=[dc.id])).status_code, 200)

        # Cross-tenant detail/print/issue/cancel return 404
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("commerce:delivery_challan_detail", args=[dc.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("commerce:delivery_challan_print", args=[dc.id])).status_code, 404)
        self.assertEqual(self.client.post(reverse("commerce:delivery_challan_issue", args=[dc.id])).status_code, 404)
