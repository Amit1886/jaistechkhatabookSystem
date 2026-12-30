"""
Batch 2 Test Suite:
1. Step 12: Invoice-wise Stock Traceability (Supplier -> PO -> GRN -> Invoice -> StockLedger -> Batch -> Sale)
2. Product Pricing: Basic (Profit/Margin/Markup), Advanced (GST/Discount/Freight/Landed Cost), Super Advanced (Min Price, History, Customer Price, Tenant Isolation)
"""
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from commerce.models import (
    CustomerProductPrice,
    Order,
    OrderItem,
    Product,
    ProductPriceHistory,
    Stock,
    Warehouse,
)
from commerce.services.pricing_service import (
    calculate_pricing_metrics,
    record_price_change,
    validate_selling_price,
)
from khataapp.models import Party
from ledger.models import StockLedger
from procurement.models import GoodsReceiptNote, ProductBatch, PurchaseInvoice, ThreeWayMatch
from procurement.traceability_service import get_batch_traceability

User = get_user_model()


class Batch2PricingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cache.delete("core_settings_registry_v1")
        cls.owner_a = User.objects.create_user(username="b2_owner_a", email="b2a@example.com", password="Password@123")
        cls.owner_b = User.objects.create_user(username="b2_owner_b", email="b2b@example.com", password="Password@123")
        cls.customer_a = Party.objects.create(owner=cls.owner_a, name="B2 Customer A", party_type="customer")
        cls.product = Product.objects.create(
            owner=cls.owner_a,
            name="B2 Pricing Item",
            sku="B2-PRICE-01",
            purchase_price=Decimal("100.00"),
            price=Decimal("150.00"),
            min_selling_price=Decimal("120.00"),
            wholesale_price=Decimal("135.00"),
            gst_rate=Decimal("18.00"),
        )

    def test_01_basic_pricing_profit_margin_markup(self):
        m = calculate_pricing_metrics(purchase_price=Decimal("100.00"), selling_price=Decimal("150.00"))
        self.assertEqual(m["gross_profit"], Decimal("50.00"))
        self.assertEqual(m["gross_margin_pct"], Decimal("33.33"))
        self.assertEqual(m["markup_pct"], Decimal("50.00"))

    def test_02_zero_cost_and_zero_sale_no_division_error(self):
        m1 = calculate_pricing_metrics(purchase_price=0, selling_price=100)
        self.assertEqual(m1["gross_profit"], Decimal("100.00"))
        self.assertEqual(m1["gross_margin_pct"], Decimal("100.00"))
        self.assertEqual(m1["markup_pct"], Decimal("0.00"))

        m2 = calculate_pricing_metrics(purchase_price=100, selling_price=0)
        self.assertEqual(m2["gross_profit"], Decimal("-100.00"))
        self.assertEqual(m2["gross_margin_pct"], Decimal("0.00"))
        self.assertEqual(m2["markup_pct"], Decimal("-100.00"))

    def test_03_advanced_gst_inclusive_discount_freight_landed_cost(self):
        # Purchase ₹118 GST-inclusive (18% -> ₹100 base) + ₹10 freight = ₹110 landed cost
        # Sale ₹236 GST-inclusive (18% -> ₹200 net) -> profit ₹90, margin 45.00%
        m = calculate_pricing_metrics(
            purchase_price=Decimal("118.00"),
            selling_price=Decimal("236.00"),
            gst_rate=Decimal("18.00"),
            gst_inclusive_purchase=True,
            gst_inclusive_sale=True,
            freight_per_unit=Decimal("10.00"),
        )
        self.assertEqual(m["base_cost"], Decimal("100.00"))
        self.assertEqual(m["landed_cost"], Decimal("110.00"))
        self.assertEqual(m["net_selling_price"], Decimal("200.00"))
        self.assertEqual(m["gross_profit"], Decimal("90.00"))
        self.assertEqual(m["gross_margin_pct"], Decimal("45.00"))

    def test_04_min_selling_price_and_override(self):
        with self.assertRaises(ValueError):
            validate_selling_price(product=self.product, proposed_price=Decimal("110.00"), user=self.owner_a, allow_override=False)

        staff = User.objects.create_user(username="b2_staff", email="b2s@example.com", password="Password@123", is_staff=True)
        approved = validate_selling_price(product=self.product, proposed_price=Decimal("110.00"), user=staff, allow_override=True)
        self.assertEqual(approved, Decimal("110.00"))

    def test_05_price_history_and_customer_price_tenant_isolation(self):
        hist = record_price_change(
            product=self.product,
            old_purchase_price=Decimal("100.00"),
            new_purchase_price=Decimal("105.00"),
            old_selling_price=Decimal("150.00"),
            new_selling_price=Decimal("160.00"),
            user=self.owner_a,
            reason="Supplier rate revision",
        )
        self.assertIsNotNone(hist)
        self.assertEqual(ProductPriceHistory.objects.filter(product=self.product).count(), 1)

        cp = CustomerProductPrice.objects.create(
            owner=self.owner_a,
            customer=self.customer_a,
            product=self.product,
            custom_price=Decimal("140.00"),
        )
        self.assertEqual(CustomerProductPrice.objects.filter(owner=self.owner_b).count(), 0)
        self.assertEqual(cp.custom_price, Decimal("140.00"))


class Batch2TraceabilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cache.delete("core_settings_registry_v1")
        cls.owner = User.objects.create_user(username="b2_tr_owner", email="b2t@example.com", password="Password@123")
        cls.supplier = Party.objects.create(owner=cls.owner, name="Shadab Traders", party_type="supplier")
        cls.customer = Party.objects.create(owner=cls.owner, name="Retail Customer", party_type="customer")
        cls.warehouse = Warehouse.objects.create(name="B2 Main Warehouse")
        cls.product = Product.objects.create(owner=cls.owner, name="B2 Trace Item", sku="B2-TR-01", price=Decimal("150.00"))
        Stock.objects.create(warehouse=cls.warehouse, product=cls.product, quantity=100)

        cls.po = Order.objects.create(
            owner=cls.owner, party=cls.supplier, warehouse=cls.warehouse, order_type="PURCHASE", status="completed"
        )
        cls.grn = GoodsReceiptNote.objects.create(
            owner=cls.owner, purchase_order=cls.po, supplier=cls.supplier, warehouse=cls.warehouse, status="accepted"
        )
        cls.pinv = PurchaseInvoice.objects.create(
            owner=cls.owner, supplier=cls.supplier, invoice_number="INV-100", invoice_total=Decimal("10000.00")
        )
        cls.batch = ProductBatch.objects.create(
            owner=cls.owner,
            batch_code="BATCH-B2-001",
            batch_number="LOT-100",
            product=cls.product,
            supplier=cls.supplier,
            warehouse=cls.warehouse,
            grn=cls.grn,
            purchase_order=cls.po,
            received_quantity=Decimal("100.00"),
            accepted_quantity=Decimal("100.00"),
            available_quantity=Decimal("35.00"),
            unit_cost=Decimal("100.00"),
        )
        ThreeWayMatch.objects.create(
            owner=cls.owner,
            match_code="MATCH-B2-001",
            purchase_order=cls.po,
            goods_receipt_note=cls.grn,
            supplier_invoice=cls.pinv,
            supplier=cls.supplier,
            status="matched",
        )
        StockLedger.objects.create(
            owner=cls.owner,
            product=cls.product,
            warehouse=cls.warehouse,
            movement="in",
            quantity_in=100,
            quantity_out=0,
            reference_type="procurement.GoodsReceiptNote",
            reference_id=cls.grn.id,
        )
        cls.sale = Order.objects.create(
            owner=cls.owner, party=cls.customer, warehouse=cls.warehouse, order_type="SALE", status="completed"
        )
        OrderItem.objects.create(order=cls.sale, product=cls.product, qty=65, price=Decimal("150.00"))

    def test_01_full_batch_traceability_chain(self):
        data = get_batch_traceability(self.batch.id, self.owner)
        self.assertEqual(data["supplier"].name, "Shadab Traders")
        self.assertEqual(data["purchase_order"].id, self.po.id)
        self.assertEqual(data["grn"].id, self.grn.id)
        self.assertEqual(data["invoices"][0].invoice_number, "INV-100")
        self.assertEqual(len(data["stock_movements"]), 1)
        self.assertEqual(len(data["sale_items"]), 1)
        self.assertFalse(data["has_historical_gap"])
        self.assertIn("Shadab Traders", data["hindi_summary"][0])
        self.assertIn("INV-100", data["hindi_summary"][1])

    def test_02_missing_historical_link_honest_fallback(self):
        orphan_batch = ProductBatch.objects.create(
            owner=self.owner,
            batch_code="BATCH-B2-ORPHAN",
            batch_number="LOT-OLD",
            product=self.product,
            warehouse=self.warehouse,
            received_quantity=Decimal("10.00"),
            available_quantity=Decimal("10.00"),
        )
        data = get_batch_traceability(orphan_batch.id, self.owner)
        self.assertTrue(data["has_historical_gap"])
        self.assertIn("Historical batch source unavailable", data["hindi_summary"][0])
