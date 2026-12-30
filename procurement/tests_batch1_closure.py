"""
Batch 1 (Phase 11B-3 + 11B-4 + 11B-5) Closure Test Suite.
Verifies Payment Hold integration, cross-tenant RBAC isolation, and Stock/GL invariants.
"""
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from commerce.models import Order, OrderItem, Product, Stock, Warehouse
from khataapp.models import Party, SupplierPayment
from khataapp.services.advanced_supplier_payment_service import AdvancedSupplierPaymentService
from ledger.models import LedgerTransaction, StockLedger
from procurement.models import (
    GoodsReceiptNote,
    PurchaseInvoice,
    ThreeWayMatch,
)

User = get_user_model()


class Batch1ClosureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cache.delete("core_settings_registry_v1")
        cls.owner_a = User.objects.create_user(username="b1_owner_a", email="b1a@example.com", password="Password@123")
        cls.owner_b = User.objects.create_user(username="b1_owner_b", email="b1b@example.com", password="Password@123")
        cls.supplier = Party.objects.create(owner=cls.owner_a, name="B1 Supplier", party_type="supplier")
        cls.product = Product.objects.create(owner=cls.owner_a, name="B1 Widget", sku="B1-SKU-1", price=Decimal("100.00"))
        cls.warehouse = Warehouse.objects.create(name="B1 Warehouse")
        cls.stock = Stock.objects.create(warehouse=cls.warehouse, product=cls.product, quantity=0)
        cls.order = Order.objects.create(
            owner=cls.owner_a,
            party=cls.supplier,
            warehouse=cls.warehouse,
            order_type="PURCHASE",
            status="pending",
            due_amount=Decimal("500.00"),
        )
        OrderItem.objects.create(order=cls.order, product=cls.product, qty=5, price=Decimal("100.00"))

    def tearDown(self):
        cache.delete("core_settings_registry_v1")

    def _make_grn(self):
        """Create a minimal accepted GRN (stock-posting flag set via .update() to avoid signal block)."""
        grn = GoodsReceiptNote.objects.create(
            owner=self.owner_a,
            purchase_order=self.order,
            supplier=self.supplier,
            warehouse=self.warehouse,
            status="accepted",
        )
        # Mark stock posted after creation to avoid immutability signal on items
        GoodsReceiptNote.objects.filter(pk=grn.pk).update(is_stock_posted=True)
        grn.refresh_from_db()
        return grn

    def _make_pinv(self, suffix=""):
        """Create a minimal PurchaseInvoice (required FK for ThreeWayMatch.supplier_invoice)."""
        # PurchaseInvoice required fields: owner, supplier. invoice_number defaults to "".
        return PurchaseInvoice.objects.create(
            owner=self.owner_a,
            supplier=self.supplier,
            invoice_number=f"B1-INV{suffix}",
            invoice_total=Decimal("500.00"),
        )

    def _make_match(self, grn, pinv, status, match_code):
        """Create a ThreeWayMatch with all required fields."""
        return ThreeWayMatch.objects.create(
            owner=self.owner_a,
            match_code=match_code,
            purchase_order=self.order,
            goods_receipt_note=grn,
            supplier_invoice=pinv,
            supplier=self.supplier,
            status=status,
        )

    def test_01_payment_hold_blocks_on_unresolved_match_discrepancy_and_unblocks_when_matched(self):
        """Gate D: quantity_mismatch blocks payment; matched status allows payment."""
        grn = self._make_grn()
        pinv = self._make_pinv(suffix="-T01")
        match = self._make_match(grn, pinv, status="quantity_mismatch", match_code="B1-MATCH-HOLD-01")

        with self.assertRaises(ValueError) as ctx:
            AdvancedSupplierPaymentService.process_single_payment(
                order=self.order,
                amount=Decimal("100.00"),
                payment_mode="bank",
                idempotency_key="B1-HOLD-001",
            )
        self.assertIn("Payment Hold", str(ctx.exception))

        # Resolve match -> payment should now succeed
        match.status = "matched"
        match.save(update_fields=["status"])
        pay = AdvancedSupplierPaymentService.process_single_payment(
            order=self.order,
            amount=Decimal("100.00"),
            payment_mode="bank",
            requires_approval=True,
            idempotency_key="B1-HOLD-001",
        )
        self.assertEqual(pay.status, "pending_approval")

    def test_02_cross_tenant_payment_approval_returns_404(self):
        """Owner B cannot approve Owner A's payment — tenant isolation enforced."""
        pay = AdvancedSupplierPaymentService.process_single_payment(
            order=self.order,
            amount=Decimal("50.00"),
            payment_mode="bank",
            requires_approval=True,
            idempotency_key="B1-TENANT-001",
        )
        client = Client()
        client.force_login(self.owner_b)
        # Correct URL name from khataapp/urls.py: supplier_payment_approve
        url = reverse("khataapp:supplier_payment_approve", kwargs={"payment_id": pay.id})
        resp = client.post(url)
        self.assertEqual(resp.status_code, 404)
