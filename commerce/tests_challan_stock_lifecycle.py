from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from commerce.models import (
    DeliveryChallan,
    DeliveryChallanItem,
    Order,
    OrderItem,
    Product,
    Stock,
    StockEntry,
    Warehouse,
)
from commerce.services.challan_stock_service import cancel_delivery_challan, issue_delivery_challan
from khataapp.models import Party

User = get_user_model()


class DeliveryChallanStockLifecycleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username="dc_owner", email="dc_owner@example.com", password="x")
        cls.other = User.objects.create_user(username="dc_other", email="dc_other@example.com", password="x")
        cls.party = Party.objects.create(owner=cls.owner, name="DC Party")
        cls.wh1 = Warehouse.objects.create(name="WH1")
        cls.wh2 = Warehouse.objects.create(name="WH2")
        cls.prod = Product.objects.create(owner=cls.owner, name="Widget", price=Decimal("100.00"))
        Stock.objects.create(product=cls.prod, warehouse=cls.wh1, quantity=10)
        Stock.objects.create(product=cls.prod, warehouse=cls.wh2, quantity=5)

    def _make_challan(self, qty=Decimal("3.00"), wh=None, order_wh=None, owner=None, order_owner=None):
        u = owner or self.owner
        ou = order_owner or u
        order = Order.objects.create(owner=ou, party=self.party, warehouse=order_wh or self.wh1)
        oi = OrderItem.objects.create(order=order, product=self.prod, qty=qty, price=Decimal("100.00"), warehouse=wh)
        ch = DeliveryChallan.objects.create(
            owner=u,
            party=self.party,
            sales_order=order,
            challan_number=f"DC-{DeliveryChallan.objects.count() + 1}",
            challan_date=timezone.localdate(),
            status="draft",
        )
        DeliveryChallanItem.objects.create(
            challan=ch,
            product=self.prod,
            description="Widget",
            dispatched_qty=qty,
            source_order_item=oi,
        )
        return ch

    def test_issue_and_cancel_success_and_idempotency(self):
        ch = self._make_challan(qty=Decimal("4.00"), wh=self.wh1)
        issue_delivery_challan(ch.id, self.owner)
        ch.refresh_from_db()
        s1 = Stock.objects.get(product=self.prod, warehouse=self.wh1)
        self.assertEqual(ch.status, "issued")
        self.assertEqual(s1.quantity, 6)
        self.assertEqual(s1.in_transit_quantity, Decimal("4.00"))
        self.assertEqual(StockEntry.objects.filter(challan=ch, movement_type="CHALLAN_ISSUE").count(), 1)
        self.assertEqual(StockEntry.objects.filter(challan=ch, movement_type="TRANSIT_IN").count(), 1)

        with self.assertRaises(ValidationError):
            issue_delivery_challan(ch.id, self.owner)

        cancel_delivery_challan(ch.id, self.owner)
        ch.refresh_from_db()
        s1.refresh_from_db()
        self.assertEqual(ch.status, "cancelled")
        self.assertEqual(s1.quantity, 10)
        self.assertEqual(s1.in_transit_quantity, Decimal("0.00"))
        self.assertEqual(StockEntry.objects.filter(challan=ch, movement_type="CHALLAN_CANCEL_REVERSAL").count(), 1)
        self.assertEqual(StockEntry.objects.filter(challan=ch, movement_type="TRANSIT_REVERSAL").count(), 1)

        with self.assertRaises(ValidationError):
            cancel_delivery_challan(ch.id, self.owner)

    def test_fractional_and_zero_quantity_rejected(self):
        ch_frac = self._make_challan(qty=Decimal("1.50"), wh=self.wh1)
        with self.assertRaises(ValidationError):
            issue_delivery_challan(ch_frac.id, self.owner)
        ch_zero = self._make_challan(qty=Decimal("0.00"), wh=self.wh1)
        with self.assertRaises(ValidationError):
            issue_delivery_challan(ch_zero.id, self.owner)

    def test_insufficient_stock_and_rollback(self):
        ch = self._make_challan(qty=Decimal("99.00"), wh=self.wh1)
        with self.assertRaises(ValidationError):
            issue_delivery_challan(ch.id, self.owner)
        s1 = Stock.objects.get(product=self.prod, warehouse=self.wh1)
        self.assertEqual(s1.quantity, 10)
        self.assertEqual(s1.in_transit_quantity, Decimal("0.00"))

    def test_conflicting_warehouse_and_cross_owner_rejected(self):
        ch_conf = self._make_challan(qty=Decimal("1.00"), wh=self.wh2, order_wh=self.wh1)
        with self.assertRaises(ValidationError):
            issue_delivery_challan(ch_conf.id, self.owner)

        ch_cross = self._make_challan(qty=Decimal("1.00"), wh=self.wh1, order_owner=self.other)
        with self.assertRaises(PermissionDenied):
            issue_delivery_challan(ch_cross.id, self.owner)

    def test_draft_cancel_no_movements(self):
        ch = self._make_challan(qty=Decimal("2.00"), wh=self.wh1)
        cancel_delivery_challan(ch.id, self.owner)
        ch.refresh_from_db()
        self.assertEqual(ch.status, "cancelled")
        self.assertEqual(StockEntry.objects.filter(challan=ch).count(), 0)

    def test_aggregate_transit_mismatch_blocks_issue_and_cancel(self):
        ch = self._make_challan(qty=Decimal("2.00"), wh=self.wh1)
        Stock.objects.filter(product=self.prod, warehouse=self.wh1).update(in_transit_quantity=Decimal("1.00"))
        with self.assertRaises(ValidationError):
            issue_delivery_challan(ch.id, self.owner)
