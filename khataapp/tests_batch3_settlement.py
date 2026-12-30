"""
Batch 3 (Step 13: Sales-based Supplier Settlement) Isolated Test Suite.
"""
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from commerce.models import Order, OrderItem, Product, Stock, Warehouse
from khataapp.models import Party, SupplierPayment
from khataapp.services.advanced_supplier_payment_service import AdvancedSupplierPaymentService
from khataapp.services.supplier_settlement_service import (
    calculate_sales_based_settlement,
    get_payment_hold_hindi_banner,
    get_supplier_financial_summary,
)
from procurement.models import GoodsReceiptNote, ProductBatch, PurchaseInvoice, ThreeWayMatch

User = get_user_model()


class Batch3SettlementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cache.delete("core_settings_registry_v1")
        cls.owner_a = User.objects.create_user(username="b3_owner_a", email="b3a@example.com", password="Password@123")
        cls.owner_b = User.objects.create_user(username="b3_owner_b", email="b3b@example.com", password="Password@123")
        cls.supplier = Party.objects.create(owner=cls.owner_a, name="B3 Supplier", party_type="supplier")
        cls.customer = Party.objects.create(owner=cls.owner_a, name="B3 Customer", party_type="customer")
        cls.warehouse = Warehouse.objects.create(name="B3 Warehouse")
        cls.product = Product.objects.create(owner=cls.owner_a, name="B3 Item", sku="B3-SKU-1", price=Decimal("150.00"))
        Stock.objects.create(warehouse=cls.warehouse, product=cls.product, quantity=100)

        # Posted invoice ₹20,000 + Draft invoice ₹5,000 (draft must NOT be in payable)
        PurchaseInvoice.objects.create(
            owner=cls.owner_a, supplier=cls.supplier, invoice_number="B3-INV-1", invoice_total=Decimal("20000.00"), status="posted"
        )
        PurchaseInvoice.objects.create(
            owner=cls.owner_a, supplier=cls.supplier,
            invoice_number="B3-INV-DRAFT", invoice_total=Decimal("5000.00"), status="draft"
        )
        cls.po = Order.objects.create(
            owner=cls.owner_a, party=cls.supplier, warehouse=cls.warehouse, order_type="PURCHASE", status="pending", due_amount=Decimal("20000.00")
        )
        cls.grn = GoodsReceiptNote.objects.create(
            owner=cls.owner_a, purchase_order=cls.po, supplier=cls.supplier, warehouse=cls.warehouse, status="accepted"
        )
        ProductBatch.objects.create(
            owner=cls.owner_a, batch_code="B3-BATCH-1", batch_number="LOT-B3", product=cls.product,
            supplier=cls.supplier, warehouse=cls.warehouse, grn=cls.grn, purchase_order=cls.po,
            received_quantity=Decimal("100.00"), available_quantity=Decimal("40.00"), unit_cost=Decimal("100.00")
        )
        sale = Order.objects.create(
            owner=cls.owner_a, party=cls.customer, warehouse=cls.warehouse, order_type="SALE", status="completed"
        )
        OrderItem.objects.create(order=sale, product=cls.product, qty=60, price=Decimal("150.00"))

    def test_01_supplier_financial_summary_excludes_draft_invoices(self):
        summary = get_supplier_financial_summary(self.supplier.id, self.owner_a)
        self.assertEqual(summary["posted_invoices_total"], Decimal("20000.00"))
        self.assertEqual(summary["draft_invoices_count"], 1)
        self.assertEqual(summary["remaining_payable"], Decimal("20000.00"))

    def test_02_sales_based_settlement_excludes_unsold_stock_and_never_fabricates_rate(self):
        res_no_rate = calculate_sales_based_settlement(self.supplier.id, self.owner_a)
        self.assertTrue(res_no_rate["contractual_rate_required"])
        self.assertIsNone(res_no_rate["settlement_amount"])
        self.assertEqual(res_no_rate["eligible_sold_qty"], Decimal("60.00"))
        self.assertEqual(res_no_rate["unsold_qty"], Decimal("40.00"))

        res_with_rate = calculate_sales_based_settlement(self.supplier.id, self.owner_a, settlement_rate=Decimal("100.00"))
        self.assertEqual(res_with_rate["settlement_amount"], Decimal("6000.00"))

    def test_03_payment_hold_hindi_banner(self):
        pinv = PurchaseInvoice.objects.filter(owner=self.owner_a, status="posted").first()
        ThreeWayMatch.objects.create(
            owner=self.owner_a, match_code="B3-MATCH-HOLD", purchase_order=self.po,
            goods_receipt_note=self.grn, supplier_invoice=pinv, supplier=self.supplier, status="quantity_mismatch"
        )
        banner = get_payment_hold_hindi_banner(self.po)
        self.assertIsNotNone(banner)
        self.assertEqual(banner["title"], "यह भुगतान अभी रुका हुआ है।")
