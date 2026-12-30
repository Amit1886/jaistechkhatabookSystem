"""
Batch 5 (Step 15: Reports, Universal Search & QR/Barcode) Isolated Test Suite.
"""
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from commerce.models import Product
from khataapp.models import Party
from procurement.models import PurchaseInvoice
from reports.step15_service import (
    generate_unique_product_sku,
    get_step15_financial_summary,
    lookup_product_by_code,
    render_offline_qr_data_uri,
    universal_search,
)

User = get_user_model()


class Batch5Step15Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cache.delete("core_settings_registry_v1")
        cls.owner_a = User.objects.create_user(username="b5_owner_a", email="b5a@example.com", password="Password@123")
        cls.owner_b = User.objects.create_user(username="b5_owner_b", email="b5b@example.com", password="Password@123")
        cls.supplier_a = Party.objects.create(owner=cls.owner_a, name="B5 Alpha Traders", party_type="supplier")
        cls.product_a = Product.objects.create(
            owner=cls.owner_a, name="B5 Widget", sku="B5-SKU-100", price=Decimal("150.00"), purchase_price=Decimal("100.00")
        )
        PurchaseInvoice.objects.create(
            owner=cls.owner_a, supplier=cls.supplier_a, invoice_number="B5-INV-01", invoice_total=Decimal("5000.00"), status="posted"
        )
        PurchaseInvoice.objects.create(
            owner=cls.owner_a, supplier=cls.supplier_a, invoice_number="B5-INV-DRAFT", invoice_total=Decimal("1200.00"), status="draft"
        )

    def test_01_universal_search_tenant_isolated(self):
        res_a = universal_search("B5", self.owner_a)
        self.assertEqual(len(res_a["products"]), 1)
        self.assertEqual(len(res_a["parties"]), 1)
        self.assertEqual(len(res_a["purchase_invoices"]), 2)

        res_b = universal_search("B5", self.owner_b)
        self.assertEqual(len(res_b["products"]), 0)
        self.assertEqual(len(res_b["parties"]), 0)
        self.assertEqual(len(res_b["purchase_invoices"]), 0)

    def test_02_financial_summary_distinguishes_draft_and_posted(self):
        summary = get_step15_financial_summary(self.owner_a)
        self.assertEqual(summary["posted_purchase_total"], Decimal("5000.00"))
        self.assertEqual(summary["draft_purchase_total"], Decimal("1200.00"))

    def test_03_barcode_generation_non_overwrite_and_lookup_isolation(self):
        # Existing SKU is never overwritten
        self.assertEqual(generate_unique_product_sku(self.product_a), "B5-SKU-100")

        # Missing SKU gets generated
        p_no_sku = Product.objects.create(owner=self.owner_a, name="B5 NoSKU", sku="", price=Decimal("50.00"))
        gen_sku = generate_unique_product_sku(p_no_sku)
        self.assertTrue(gen_sku.startswith("BLT-"))

        # Lookup is tenant-isolated
        self.assertIsNotNone(lookup_product_by_code("B5-SKU-100", self.owner_a))
        self.assertIsNone(lookup_product_by_code("B5-SKU-100", self.owner_b))

    def test_04_offline_qr_generation(self):
        uri = render_offline_qr_data_uri("B5-SKU-100")
        self.assertTrue(uri.startswith("data:image/png;base64,"))
