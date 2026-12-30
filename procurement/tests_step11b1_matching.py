"""
Phase 11B-1 Automated Verification Suite — Three-Way Matching Calculation Correctness.

Tests ONLY Phase 11B-1 scope:
- Exact / Partial / Multi-GRN / Multi-Invoice matching
- Cumulative accepted qty accounting (rejected/damaged/hold/prior billed/POSTED debit notes)
- Unit conversion via ProductUnit
- Line-identity matching hierarchy (grn_item_id -> po_item_id -> unambiguous product_id)
- Same-product multiple-line ambiguity, product=None, duplicate refs, missing GRN/bill lines
- Configurable tolerances via core_settings (SettingDefinition / SettingValue per tenant)
- Rate tolerance vs absolute cap, strict GST slab vs rounding tolerance, GST inclusive/exclusive
- Item & header discounts, freight charges, header round-off
- Duplicate normalized invoice number detection
- Regression replications (PurchaseInvoice 26-29 / GRN 42 patterns & TAX_MISMATCH fix)
- Zero mutation guarantee for GL (LedgerTransaction), Stock (StockLedger), SupplierPayment, ReturnNote
- View rendering, Hinglish UI explanations, clickable attributes, and cross-tenant isolation
"""

import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from commerce.models import Invoice, Order, OrderItem, Product, Warehouse
from core_settings.models import SettingDefinition, SettingValue
from core_settings.services import sync_settings_registry
from khataapp.models import Party, SupplierPayment
from ledger.models import LedgerTransaction, ReturnNote, ReturnNoteItem, StockLedger
from procurement.grn_workflow_service import ThreeWayMatchingService
from procurement.models import (
    GoodsReceiptItem,
    GoodsReceiptNote,
    MatchDiscrepancy,
    ProductUnit,
    PurchaseInvoice,
    PurchaseItem,
    ThreeWayMatch,
)

User = get_user_model()


class Step11B1MatchingCalculationTests(TestCase):
    """Comprehensive tests for Phase 11B-1 Three-Way Matching Engine and UI."""

    @classmethod
    def setUpTestData(cls):
        sync_settings_registry()

    def setUp(self):
        uid = uuid.uuid4().hex[:8]
        self.owner = User.objects.create_user(
            username=f"m_owner_{uid}",
            email=f"m_owner_{uid}@example.com",
            password="Password123!",
            is_staff=True,
        )
        self.other_owner = User.objects.create_user(
            username=f"m_other_{uid}",
            email=f"m_other_{uid}@example.com",
            password="Password123!",
            is_staff=True,
        )
        self.warehouse = Warehouse.objects.create(name=f"Main WH {uid}", location="Delhi")

        self.supplier = Party.objects.create(
            owner=self.owner,
            name="Sharma Wholesale Traders",
            party_type="supplier",
            mobile="9876543210",
        )
        self.other_supplier = Party.objects.create(
            owner=self.other_owner,
            name="Verma Distributors",
            party_type="supplier",
            mobile="9876500000",
        )
        self.prod_a = Product.objects.create(
            owner=self.owner,
            name="Basmati Rice 25Kg",
            sku=f"RICE-{uid}-A",
            price=Decimal("1000.00"),
            unit="bag",
            gst_rate=Decimal("0.00"),
        )
        self.prod_b = Product.objects.create(
            owner=self.owner,
            name="Refined Oil Tin",
            sku=f"OIL-{uid}-B",
            price=Decimal("500.00"),
            unit="pcs",
            gst_rate=Decimal("12.00"),
        )
        self.prod_kg = Product.objects.create(
            owner=self.owner,
            name="Loose Sugar",
            sku=f"SUGAR-{uid}-K",
            price=Decimal("40.00"),
            unit="kg",
            gst_rate=Decimal("5.00"),
        )
        ProductUnit.objects.create(
            owner=self.owner,
            product=self.prod_kg,
            unit_name="bag",
            multiplier=Decimal("50.000000"),
            synonyms=["bori", "sack"],
        )

    def _snapshot_side_effect_counts(self):
        return (
            LedgerTransaction.objects.count(),
            StockLedger.objects.count(),
            SupplierPayment.objects.count(),
            ReturnNote.objects.count(),
        )

    def _assert_no_financial_stock_mutations(self, before):
        self.assertEqual(self._snapshot_side_effect_counts(), before)

    def _make_po(self, *, owner=None, supplier=None, items=None, tax_percent=Decimal("0.00"),
                 discount_amount=Decimal("0.00"), bill_sundry=None, inv_no=None):
        owner = owner or self.owner
        supplier = supplier or self.supplier
        code = inv_no or f"PO-{uuid.uuid4().hex[:6].upper()}"
        po = Order.objects.create(
            owner=owner,
            party=supplier,
            order_type="PURCHASE",
            status="accepted",
            invoice_number=code,
            tax_percent=tax_percent,
            discount_amount=discount_amount,
            bill_sundry=bill_sundry or [],
        )
        created_items = []
        for spec in (items or []):
            created_items.append(
                OrderItem.objects.create(
                    order=po,
                    product=spec.get("product"),
                    raw_name=spec.get("raw_name", ""),
                    qty=spec["qty"],
                    price=spec["price"],
                    tax_percent=spec.get("tax_percent", tax_percent),
                )
            )
        return po, created_items

    def _make_grn(self, po, item_specs, *, status="accepted", is_stock_posted=True, owner=None):
        owner = owner or self.owner
        grn = GoodsReceiptNote.objects.create(
            owner=owner,
            grn_number=f"GRN-{uuid.uuid4().hex[:8].upper()}",
            purchase_order=po,
            supplier=po.party,
            warehouse=po.warehouse or self.warehouse,
            status=status,
            is_stock_posted=False,
        )
        grn_items = []
        total_landed = Decimal("0.00")
        for spec in item_specs:
            poi = spec["po_item"]
            acc = Decimal(str(spec["accepted"]))
            rej = Decimal(str(spec.get("rejected", 0)))
            dmg = Decimal(str(spec.get("damaged", 0)))
            hold = Decimal(str(spec.get("hold", 0)))
            short = Decimal(str(spec.get("short", 0)))
            cost = Decimal(str(spec.get("unit_cost", poi.price)))
            rec = acc + rej + dmg + hold
            gi = GoodsReceiptItem.objects.create(
                grn=grn,
                po_item=poi,
                product=poi.product,
                ordered_quantity=poi.qty,
                received_quantity=rec,
                accepted_quantity=acc,
                rejected_quantity=rej,
                damaged_quantity=dmg,
                hold_quantity=hold,
                short_quantity=short,
                unit_cost=cost,
            )
            grn_items.append(gi)
            total_landed += acc * cost
        if is_stock_posted:
            GoodsReceiptNote.objects.filter(pk=grn.pk).update(is_stock_posted=True)
            grn.is_stock_posted = True
        return grn, grn_items

    def _make_pinv(self, po, item_specs, *, total=None, inv_no=None, status="draft",
                   metadata=None, owner=None, supplier=None):
        owner = owner or self.owner
        supplier = supplier or po.party
        if total is None:
            calc = Decimal("0.00")
            for s in item_specs:
                qty = Decimal(str(s["qty"]))
                rate = Decimal(str(s["rate"]))
                gst = Decimal(str(s.get("gst_rate", 0)))
                disc = Decimal(str(s.get("discount_amount", 0)))
                line_sub = (qty * rate) - disc
                if (metadata or {}).get("is_gst_inclusive"):
                    calc += line_sub
                else:
                    calc += line_sub + (line_sub * gst / Decimal("100.00"))
            meta_dict = metadata or {}
            calc -= Decimal(str(meta_dict.get("discount_amount", 0)))
            calc += Decimal(str(meta_dict.get("freight_charges", 0))) + Decimal(str(meta_dict.get("other_charges", 0)))
            total = calc.quantize(Decimal("0.01"))

        pinv = PurchaseInvoice.objects.create(
            owner=owner,
            supplier=supplier,
            order=po,
            invoice_number=inv_no or f"BILL-{uuid.uuid4().hex[:6].upper()}",
            invoice_date=timezone.localdate(),
            invoice_total=Decimal(str(total)),
            status="draft",
            metadata=metadata or {},
        )
        p_items = []
        for s in item_specs:
            qty = Decimal(str(s["qty"]))
            rate = Decimal(str(s["rate"]))
            gst = Decimal(str(s.get("gst_rate", 0)))
            amt = s.get("amount")
            if amt is None:
                sub = qty * rate - Decimal(str(s.get("discount_amount", 0)))
                amt = sub if (metadata or {}).get("is_gst_inclusive") else (sub + sub * gst / Decimal("100.00"))
            pi = PurchaseItem.objects.create(
                purchase_invoice=pinv,
                product=s.get("product"),
                raw_name=s.get("raw_name", ""),
                qty=qty,
                unit=s.get("unit", ""),
                rate=rate,
                gst_rate=gst,
                amount=Decimal(str(amt)).quantize(Decimal("0.01")),
            )
            p_items.append(pi)
        if status != "draft":
            PurchaseInvoice.objects.filter(pk=pinv.pk).update(status=status)
            pinv.status = status
        return pinv, p_items

    def _set_owner_policy(self, owner, overrides):
        defn = SettingDefinition.objects.get(key="procurement_match_tolerance_policy")
        base = dict(ThreeWayMatchingService.DEFAULT_TOLERANCE_POLICY)
        base.update(overrides)
        SettingValue.objects.update_or_create(
            definition=defn,
            owner=owner,
            defaults={"value": base, "updated_by": owner},
        )

    # 1. Exact Match
    def test_01_exact_three_way_match(self):
        before = self._snapshot_side_effect_counts()
        po, [poi] = self._make_po(items=[{"product": self.prod_b, "qty": 10, "price": Decimal("500.00"), "tax_percent": Decimal("12.00")}], tax_percent=Decimal("12.00"))
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 10}])
        inv, _ = self._make_pinv(po, [{"product": self.prod_b, "qty": 10, "rate": Decimal("500.00"), "gst_rate": Decimal("12.00")}])

        match = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        self.assertEqual(match.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertEqual(match.quantity_variance, Decimal("0.00"))
        self.assertEqual(match.price_variance, Decimal("0.00"))
        self.assertEqual(match.tax_variance, Decimal("0.00"))
        self.assertEqual(match.net_variance, Decimal("0.00"))
        self.assertEqual(match.discrepancies.count(), 0)
        self._assert_no_financial_stock_mutations(before)

    # 2. Partial GRN Single Bill Clean
    def test_02_partial_grn_single_bill_clean(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 10, "price": Decimal("1000.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 6, "short": 4}], status="partially_accepted")
        inv, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 6, "rate": Decimal("1000.00")}])

        match = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        self.assertEqual(match.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertEqual(match.net_variance, Decimal("0.00"))

    # 3. Missing unbilled item blocked when allow_partial_invoicing=False
    def test_03_partial_invoicing_disallowed_flags_missing_accepted_line(self):
        self._set_owner_policy(self.owner, {"allow_partial_invoicing": False})
        po, [poi_a, poi_b] = self._make_po(items=[
            {"product": self.prod_a, "qty": 5, "price": Decimal("1000.00")},
            {"product": self.prod_b, "qty": 4, "price": Decimal("500.00")},
        ])
        grn, _ = self._make_grn(po, [{"po_item": poi_a, "accepted": 5}, {"po_item": poi_b, "accepted": 4}])
        inv, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 5, "rate": Decimal("1000.00")}])

        match = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        self.assertNotEqual(match.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertTrue(match.discrepancies.filter(remarks__icontains="Missing invoice line").exists())

    # 4. Multi-GRN Single Consolidated Invoice
    def test_04_multi_grn_single_invoice(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 10, "price": Decimal("1000.00")}])
        grn1, _ = self._make_grn(po, [{"po_item": poi, "accepted": 4}], status="partially_accepted")
        grn2, _ = self._make_grn(po, [{"po_item": poi, "accepted": 6}], status="accepted")
        inv, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 10, "rate": Decimal("1000.00")}])

        match = ThreeWayMatchingService.perform_match(
            owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn1.id, supplier_invoice_id=inv.id,
            additional_grn_ids=[grn2.id],
        )
        inv.refresh_from_db()
        self.assertEqual(match.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertEqual(inv.metadata["linked_grn_ids"], sorted([grn1.id, grn2.id]))

    # 5. Single GRN Multi-Invoice Partial
    def test_05_single_grn_two_partial_invoices_clean(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 10, "price": Decimal("1000.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 10}])
        inv1, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 4, "rate": Decimal("1000.00")}], status="draft")
        inv2, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 6, "rate": Decimal("1000.00")}], status="draft")

        m1 = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv1.id)
        m2 = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv2.id)
        self.assertEqual(m1.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertEqual(m2.status, ThreeWayMatch.MatchStatus.MATCHED)

    # 6. Cumulative Overbilling Across Two Invoices
    def test_06_cumulative_overbilling_across_two_invoices(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 10, "price": Decimal("1000.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 10}])
        inv1, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 6, "rate": Decimal("1000.00")}], status="draft")
        inv2, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 5, "rate": Decimal("1000.00")}], status="draft")

        ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv1.id)
        m2 = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv2.id)
        self.assertEqual(m2.status, ThreeWayMatch.MatchStatus.OVER_INVOICED)
        self.assertEqual(m2.quantity_variance, Decimal("1.00"))
        self.assertEqual(m2.net_variance, Decimal("1000.00"))

    # 7. Cancelled/Failed/Duplicate Invoices Excluded from Prior Billed
    def test_07_cancelled_failed_duplicate_prior_invoices_excluded(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 10, "price": Decimal("1000.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 10}])
        self._make_pinv(po, [{"product": self.prod_a, "qty": 10, "rate": Decimal("1000.00")}], status="failed", inv_no="FAIL-01")
        self._make_pinv(po, [{"product": self.prod_a, "qty": 10, "rate": Decimal("1000.00")}], status="duplicate", inv_no="DUP-01")
        inv_valid, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 10, "rate": Decimal("1000.00")}], status="draft", inv_no="VALID-01")

        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_valid.id)
        self.assertEqual(m.status, ThreeWayMatch.MatchStatus.MATCHED)

    # 8. Rejected, Damaged, and Hold Quantities Excluded
    def test_08_rejected_damaged_hold_excluded_from_billable(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 10, "price": Decimal("1000.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 6, "rejected": 2, "damaged": 1, "hold": 1}], status="partially_accepted")
        inv, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 8, "rate": Decimal("1000.00")}])

        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        self.assertEqual(m.status, ThreeWayMatch.MatchStatus.OVER_INVOICED)
        self.assertEqual(m.quantity_variance, Decimal("2.00"))
        self.assertIn("rejected", m.discrepancies.first().remarks.lower())

    # 9. Unit Conversion (Bag -> Kg)
    def test_09_unit_conversion_bag_to_kg_match(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_kg, "qty": 100, "price": Decimal("40.00"), "tax_percent": Decimal("5.00")}], tax_percent=Decimal("5.00"))
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 100}])
        # 2 bags = 100 kg @ Rs 2000/bag (= Rs 40/kg)
        inv, _ = self._make_pinv(po, [{"product": self.prod_kg, "qty": 2, "unit": "bag", "rate": Decimal("2000.00"), "gst_rate": Decimal("5.00")}])

        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        inv.refresh_from_db()
        self.assertEqual(m.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertEqual(inv.metadata["step11b1_audit"]["lines"][0]["billed_qty_base"], "100.000")

    # 10. Synonym Unit Conversion ("bori" -> "bag" -> 50 kg)
    def test_10_unit_synonym_conversion_and_missing_unit_error(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_kg, "qty": 50, "price": Decimal("40.00"), "tax_percent": Decimal("5.00")}], tax_percent=Decimal("5.00"))
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 50}])
        inv_syn, _ = self._make_pinv(po, [{"product": self.prod_kg, "qty": 1, "unit": "bori", "rate": Decimal("2000.00"), "gst_rate": Decimal("5.00")}])
        m_ok = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_syn.id)
        self.assertEqual(m_ok.status, ThreeWayMatch.MatchStatus.MATCHED)

        inv_bad_unit, _ = self._make_pinv(po, [{"product": self.prod_kg, "qty": 1, "unit": "mystery_crate", "rate": Decimal("2000.00"), "gst_rate": Decimal("5.00")}])
        inv_syn.status = "cancelled"
        inv_syn.save(update_fields=["status"])
        m_err = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_bad_unit.id)
        self.assertEqual(m_err.status, ThreeWayMatch.MatchStatus.REQUIRES_APPROVAL)
        self.assertIn("Unit conversion missing", m_err.exception_notes)

    # 11. Line-Identity via grn_item_id for Same-Product Multiple Lines
    def test_11_line_identity_grn_item_id_same_product_multiple_lines(self):
        po, [poi1, poi2] = self._make_po(items=[
            {"product": self.prod_a, "qty": 4, "price": Decimal("1000.00")},
            {"product": self.prod_a, "qty": 6, "price": Decimal("1200.00")},
        ])
        grn, [gi1, gi2] = self._make_grn(po, [
            {"po_item": poi1, "accepted": 4, "unit_cost": Decimal("1000.00")},
            {"po_item": poi2, "accepted": 6, "unit_cost": Decimal("1200.00")},
        ])
        inv, [ii1, ii2] = self._make_pinv(po, [
            {"product": self.prod_a, "qty": 4, "rate": Decimal("1000.00")},
            {"product": self.prod_a, "qty": 6, "rate": Decimal("1200.00")},
        ])
        inv.metadata = {"line_mappings": {str(ii1.id): {"grn_item_id": gi1.id}, str(ii2.id): {"grn_item_id": gi2.id}}}
        inv.save(update_fields=["metadata"])

        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        inv.refresh_from_db()
        self.assertEqual(m.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertEqual(inv.metadata["step11b1_audit"]["lines"][0]["identity_method"], "grn_item_id")

    # 12. Same-Product Multi-Line Without Line Mapping Rejected as Ambiguous (No .first() guessing)
    def test_12_ambiguous_same_product_without_line_mapping_flagged(self):
        po, [poi1, poi2] = self._make_po(items=[
            {"product": self.prod_a, "qty": 4, "price": Decimal("1000.00")},
            {"product": self.prod_a, "qty": 6, "price": Decimal("1200.00")},
        ])
        grn, _ = self._make_grn(po, [
            {"po_item": poi1, "accepted": 4},
            {"po_item": poi2, "accepted": 6},
        ])
        inv, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 4, "rate": Decimal("1000.00")}])

        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        self.assertNotEqual(m.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertIn("Ambiguous SKU match", m.exception_notes)

    # 13. product=None Extra / Unmapped Invoice Line Safe Handling
    def test_13_null_product_extra_invoice_line_no_crash(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 5, "price": Decimal("1000.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 5}])
        inv, _ = self._make_pinv(po, [
            {"product": self.prod_a, "qty": 5, "rate": Decimal("1000.00")},
            {"product": None, "raw_name": "Extra Mystery Packing", "qty": 1, "rate": Decimal("250.00")},
        ])

        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        self.assertIn(m.status, [ThreeWayMatch.MatchStatus.QUANTITY_MISMATCH, ThreeWayMatch.MatchStatus.REQUIRES_APPROVAL])
        self.assertIn("Extra / unlinked invoice line", m.exception_notes)

    # 14. Missing GRN Line for Billed PO Item & Duplicate Line Mapping
    def test_14_missing_grn_line_and_duplicate_grn_ref_flagged(self):
        po, [poi_a, poi_b] = self._make_po(items=[
            {"product": self.prod_a, "qty": 5, "price": Decimal("1000.00")},
            {"product": self.prod_b, "qty": 5, "price": Decimal("500.00")},
        ])
        grn, [gi_a] = self._make_grn(po, [{"po_item": poi_a, "accepted": 5}])  # poi_b never received!
        inv, [ii1, ii2, ii3] = self._make_pinv(po, [
            {"product": self.prod_a, "qty": 2, "rate": Decimal("1000.00")},
            {"product": self.prod_a, "qty": 2, "rate": Decimal("1000.00")},
            {"product": self.prod_b, "qty": 3, "rate": Decimal("500.00")},
        ])
        inv.metadata = {"line_mappings": {str(ii1.id): {"grn_item_id": gi_a.id}, str(ii2.id): {"grn_item_id": gi_a.id}, str(ii3.id): {"po_item_id": poi_b.id}}}
        inv.save(update_fields=["metadata"])

        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        self.assertNotEqual(m.status, ThreeWayMatch.MatchStatus.MATCHED)
        remarks = " ".join(d.remarks for d in m.discrepancies.all())
        self.assertIn("Duplicate GRN line reference", remarks)
        self.assertIn("Missing GRN receipt", remarks)

    # 15. Rate Within 2% Tolerance vs Exceeding Rate Tolerance / Abs Cap
    def test_15_rate_tolerance_and_absolute_cap(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 5, "price": Decimal("1000.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 5}])
        inv_ok, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 5, "rate": Decimal("1015.00")}])  # +1.5% <= 2%
        m_ok = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_ok.id)
        self.assertEqual(m_ok.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertEqual(m_ok.net_variance, Decimal("75.00"))

        # Now enforce strict absolute cap of Rs 10/unit -> same +15 variance fails!
        self._set_owner_policy(self.owner, {"rate_variance_max_abs": "10.00"})
        m_cap = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_ok.id)
        self.assertEqual(m_cap.status, ThreeWayMatch.MatchStatus.PRICE_MISMATCH)

    # 16. Zero / Negative Rate Manipulation & GST Slab Mismatch Never Masked
    def test_16_zero_rate_and_gst_slab_mismatch_flagged(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_b, "qty": 4, "price": Decimal("500.00"), "tax_percent": Decimal("12.00")}], tax_percent=Decimal("12.00"))
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 4}])
        inv_gst_err, _ = self._make_pinv(po, [{"product": self.prod_b, "qty": 4, "rate": Decimal("500.00"), "gst_rate": Decimal("18.00")}])
        m_gst = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_gst_err.id)
        self.assertEqual(m_gst.status, ThreeWayMatch.MatchStatus.TAX_MISMATCH)
        self.assertEqual(m_gst.tax_variance, Decimal("120.00"))

        inv_gst_err.status = "cancelled"
        inv_gst_err.save(update_fields=["status"])
        inv_zero, _ = self._make_pinv(po, [{"product": self.prod_b, "qty": 4, "rate": Decimal("0.00"), "gst_rate": Decimal("12.00")}])
        m_zero = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_zero.id)
        self.assertEqual(m_zero.status, ThreeWayMatch.MatchStatus.PRICE_MISMATCH)

    # 17. GST Rounding Tolerance (<= 0.50 passes, > 0.50 fails)
    def test_17_gst_amount_rounding_tolerance(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_b, "qty": 1, "price": Decimal("500.00"), "tax_percent": Decimal("12.00")}], tax_percent=Decimal("12.00"))
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 1}])
        # Expected tax = 60.00; claim 60.40 via metadata tax_amount (within 0.50 rounding)
        inv_ok, [ii] = self._make_pinv(po, [{"product": self.prod_b, "qty": 1, "rate": Decimal("500.00"), "gst_rate": Decimal("12.00")}], total=Decimal("560.40"))
        inv_ok.metadata = {"line_mappings": {str(ii.id): {"tax_amount": "60.40"}}}
        inv_ok.save(update_fields=["metadata"])
        m_ok = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_ok.id)
        self.assertEqual(m_ok.status, ThreeWayMatch.MatchStatus.MATCHED)

        inv_ok.status = "cancelled"
        inv_ok.save(update_fields=["status"])
        inv_bad, [ii2] = self._make_pinv(po, [{"product": self.prod_b, "qty": 1, "rate": Decimal("500.00"), "gst_rate": Decimal("12.00")}], total=Decimal("560.80"))
        inv_bad.metadata = {"line_mappings": {str(ii2.id): {"tax_amount": "60.80"}}}
        inv_bad.save(update_fields=["metadata"])
        m_bad = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_bad.id)
        self.assertEqual(m_bad.status, ThreeWayMatch.MatchStatus.TAX_MISMATCH)

    # 18. GST-Inclusive Tax Extraction Matches PO Base Rate
    def test_18_gst_inclusive_invoice_extraction(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_b, "qty": 5, "price": Decimal("100.00"), "tax_percent": Decimal("18.00")}], tax_percent=Decimal("18.00"))
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 5, "unit_cost": Decimal("100.00")}])
        inv, _ = self._make_pinv(
            po,
            [{"product": self.prod_b, "qty": 5, "rate": Decimal("118.00"), "gst_rate": Decimal("18.00")}],
            total=Decimal("590.00"),
            metadata={"is_gst_inclusive": True},
        )
        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        self.assertEqual(m.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertEqual(m.net_variance, Decimal("0.00"))

    # 19. Item Discount & Header Discount Reconciliation
    def test_19_item_and_header_discount_reconciliation(self):
        po, [poi] = self._make_po(
            items=[{"product": self.prod_a, "qty": 5, "price": Decimal("1000.00")}],
            discount_amount=Decimal("500.00"),
        )
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 5}])
        # Supplier gave 500 header discount -> matches cleanly
        inv_ok, _ = self._make_pinv(
            po,
            [{"product": self.prod_a, "qty": 5, "rate": Decimal("1000.00")}],
            total=Decimal("4500.00"),
            metadata={"discount_amount": "500.00"},
        )
        m_ok = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_ok.id)
        self.assertEqual(m_ok.status, ThreeWayMatch.MatchStatus.MATCHED)

        inv_ok.status = "cancelled"
        inv_ok.save(update_fields=["status"])
        # Supplier omitted PO's 500 discount -> flagged!
        inv_missing_disc, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 5, "rate": Decimal("1000.00")}], total=Decimal("5000.00"))
        m_bad = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_missing_disc.id)
        self.assertEqual(m_bad.status, ThreeWayMatch.MatchStatus.REQUIRES_APPROVAL)
        self.assertIn("Missing PO discount", m_bad.exception_notes)

    # 20. Freight / Other Charges & Header Round-Off Thresholds
    def test_20_freight_and_round_off_checks(self):
        po, [poi] = self._make_po(
            items=[{"product": self.prod_a, "qty": 5, "price": Decimal("1000.00")}],
            bill_sundry=[{"name": "Freight", "amount": 200}],
        )
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 5}])
        # Expected 5200 with Rs 200 freight + Rs 0.50 round-off (<= Rs 1.00 max)
        inv_ok, _ = self._make_pinv(
            po,
            [{"product": self.prod_a, "qty": 5, "rate": Decimal("1000.00")}],
            total=Decimal("5200.50"),
            metadata={"freight_charges": "200.00"},
        )
        m_ok = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_ok.id)
        self.assertEqual(m_ok.status, ThreeWayMatch.MatchStatus.MATCHED)

        inv_ok.status = "cancelled"
        inv_ok.save(update_fields=["status"])
        # Unauthorized extra freight (300 vs 200) and big round-off (5215)
        inv_bad, _ = self._make_pinv(
            po,
            [{"product": self.prod_a, "qty": 5, "rate": Decimal("1000.00")}],
            total=Decimal("5315.00"),
            metadata={"freight_charges": "300.00"},
        )
        m_bad = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_bad.id)
        self.assertEqual(m_bad.status, ThreeWayMatch.MatchStatus.REQUIRES_APPROVAL)
        remarks = " ".join(d.remarks for d in m_bad.discrepancies.all())
        self.assertIn("Freight", remarks)
        self.assertIn("round-off", remarks)

    # 21. Normalized Duplicate Invoice Number Detection
    def test_21_duplicate_normalized_invoice_number_detection(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 10, "price": Decimal("1000.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 10}])
        self._make_pinv(po, [{"product": self.prod_a, "qty": 4, "rate": Decimal("1000.00")}], inv_no="SUP/2026-009", status="posted")
        inv_dup, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 4, "rate": Decimal("1000.00")}], inv_no=" sup 2026 009 ")

        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_dup.id)
        self.assertEqual(m.status, ThreeWayMatch.MatchStatus.DUPLICATE_INVOICE)
        self.assertIn("Duplicate invoice number", m.exception_notes)

    # 22. POSTED Debit Note (ReturnNote) Reducts Billable Qty; DRAFT/CANCELLED Ignored
    def test_22_posted_debit_note_deduction_and_draft_ignored(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 10, "price": Decimal("1000.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 10}])
        comm_inv = Invoice.objects.create(order=po, number=f"CINV-{uuid.uuid4().hex[:6]}", amount=Decimal("10000.00"))

        draft_dn = ReturnNote.objects.create(owner=self.owner, invoice=comm_inv, note_type=ReturnNote.NoteType.DEBIT, status=ReturnNote.Status.DRAFT, total_amount=Decimal("3000.00"))
        ReturnNoteItem.objects.create(note=draft_dn, product=self.prod_a, quantity=Decimal("3.00"), rate=Decimal("1000.00"))

        inv_10, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 10, "rate": Decimal("1000.00")}])
        m_before_post = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_10.id)
        self.assertEqual(m_before_post.status, ThreeWayMatch.MatchStatus.MATCHED)  # Draft DN ignored

        draft_dn.status = ReturnNote.Status.POSTED
        draft_dn.save(update_fields=["status"])
        m_after_post = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_10.id)
        self.assertEqual(m_after_post.status, ThreeWayMatch.MatchStatus.OVER_INVOICED)
        self.assertEqual(m_after_post.quantity_variance, Decimal("3.00"))

    # 23. Regression Replications: INV-SUPP-MATCH-01 / QTY-ERR / PRICE-ERR / TAX-ERR on GRN 42 Pattern
    def test_23_regression_grn42_and_tax_err_never_false_matched(self):
        before = self._snapshot_side_effect_counts()
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 10, "price": Decimal("1000.00"), "tax_percent": Decimal("0.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 6, "rejected": 0, "short": 4}], status="partially_accepted")

        # 26: Exact match on 6 units @ 1000 = 6000
        inv26, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 6, "rate": Decimal("1000.00")}], inv_no="INV-SUPP-MATCH-01", status="draft")
        m26 = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv26.id)
        self.assertEqual(m26.status, ThreeWayMatch.MatchStatus.MATCHED)

        # 29: Tax Err isolated check -> 6 @ 1000 + 18% GST = 7080 vs PO 0% GST -> MUST be TAX_MISMATCH!
        inv26.status = "cancelled"
        inv26.save(update_fields=["status"])
        inv29, _ = self._make_pinv(
            po,
            [{"product": self.prod_a, "qty": 6, "rate": Decimal("1000.00"), "gst_rate": Decimal("18.00")}],
            inv_no="INV-SUPP-TAX-ERR",
            total=Decimal("7080.00"),
        )
        m29 = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv29.id)
        self.assertEqual(m29.status, ThreeWayMatch.MatchStatus.TAX_MISMATCH)
        self.assertEqual(m29.tax_variance, Decimal("1080.00"))
        self.assertEqual(m29.net_variance, Decimal("1080.00"))

        # 27: Qty Err -> 10 vs 6 accepted -> OVER_INVOICED
        inv29.status = "cancelled"
        inv29.save(update_fields=["status"])
        inv27, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 10, "rate": Decimal("1000.00")}], inv_no="INV-SUPP-QTY-ERR")
        m27 = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv27.id)
        self.assertEqual(m27.status, ThreeWayMatch.MatchStatus.OVER_INVOICED)

        # 28: Price Err -> 6 @ 1200 -> PRICE_MISMATCH
        inv27.status = "cancelled"
        inv27.save(update_fields=["status"])
        inv28, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 6, "rate": Decimal("1200.00")}], inv_no="INV-SUPP-PRICE-ERR")
        m28 = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv28.id)
        self.assertEqual(m28.status, ThreeWayMatch.MatchStatus.PRICE_MISMATCH)
        self._assert_no_financial_stock_mutations(before)

    # 24. Guardrails: Unposted GRN, Wrong Owner, Non-Itemized Invoice
    def test_24_validation_guards_and_cross_tenant_rejection(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 5, "price": Decimal("1000.00")}])
        grn_unposted, _ = self._make_grn(po, [{"po_item": poi, "accepted": 5}], status="inspected", is_stock_posted=False)
        grn_ok, _ = self._make_grn(po, [{"po_item": poi, "accepted": 5}])
        inv, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 5, "rate": Decimal("1000.00")}])

        with self.assertRaises(ValidationError):
            ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn_unposted.id, supplier_invoice_id=inv.id)

        with self.assertRaises(ValidationError):
            ThreeWayMatchingService.perform_match(owner=self.other_owner, purchase_order_id=po.id, goods_receipt_id=grn_ok.id, supplier_invoice_id=inv.id)

        inv_empty = PurchaseInvoice.objects.create(owner=self.owner, supplier=self.supplier, order=po, invoice_number="NO-LINES", invoice_total=Decimal("5000.00"))
        m_empty = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn_ok.id, supplier_invoice_id=inv_empty.id)
        self.assertEqual(m_empty.status, ThreeWayMatch.MatchStatus.OVER_INVOICED) if m_empty.quantity_variance > 0 else self.assertEqual(m_empty.status, ThreeWayMatch.MatchStatus.QUANTITY_MISMATCH)

    # 25. Policy Isolation Across Tenants
    def test_25_tolerance_policy_tenant_isolated(self):
        self._set_owner_policy(self.owner, {"rate_variance_tolerance_pct": "10.00"})
        p_a = ThreeWayMatchingService.get_match_tolerance_policy(self.owner)
        p_b = ThreeWayMatchingService.get_match_tolerance_policy(self.other_owner)
        self.assertEqual(p_a["rate_variance_tolerance_pct"], "10.00")
        self.assertEqual(p_b["rate_variance_tolerance_pct"], "2.00")

    # 26. View, Hinglish Context, Multi-GRN POST Form, Exception Queue & Tenant Isolation
    def test_26_matching_views_hinglish_ui_and_tenant_isolation(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_b, "qty": 5, "price": Decimal("500.00"), "tax_percent": Decimal("12.00")}], tax_percent=Decimal("12.00"))
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 5}])
        inv_err, _ = self._make_pinv(po, [{"product": self.prod_b, "qty": 5, "rate": Decimal("500.00"), "gst_rate": Decimal("18.00")}], inv_no="BILL-GST-ERR")

        self.client.force_login(self.owner)
        dash = self.client.get(reverse("procurement:three_way_match_dashboard"))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, "Hisaab Milao")
        self.assertContains(dash, "Advanced Policy Settings")

        # Execute match via HTTP POST
        resp = self.client.post(
            reverse("procurement:perform_three_way_match"),
            {"po_id": str(po.id), "grn_id": str(grn.id), "invoice_id": str(inv_err.id)},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        match = ThreeWayMatch.objects.get(owner=self.owner, supplier_invoice=inv_err)
        self.assertEqual(match.status, ThreeWayMatch.MatchStatus.TAX_MISMATCH)
        self.assertContains(resp, "Kya Galti Mili?")
        self.assertContains(resp, "Tax / GST mein Antar")
        self.assertContains(resp, "Advanced Details")
        self.assertContains(resp, 'data-ref-type="purchase_order"')
        self.assertContains(resp, 'data-ref-type="grn"')
        self.assertContains(resp, 'data-ref-type="purchase_invoice"')

        # Exception Queue includes TAX_MISMATCH and owner isolation holds
        eq = self.client.get(reverse("procurement:exception_queue"))
        self.assertEqual(eq.status_code, 200)
        self.assertContains(eq, match.match_code)

        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(reverse("procurement:match_detail", args=[match.id])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("procurement:exception_queue")), match.match_code)

    # 27. Non-numeric / Cross-tenant HTTP POST Safety (Zero Traceback Leaks)
    def test_27_invalid_post_params_safe_user_error(self):
        self.client.force_login(self.owner)
        resp = self.client.post(
            reverse("procurement:perform_three_way_match"),
            {"po_id": "bad", "grn_id": "999999", "invoice_id": "abc"},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Invalid PO, GRN, or Supplier Invoice selection.")
        self.assertNotContains(resp, "Traceback")

    # 28. Negative Price Manipulation / Large Price Drop Beyond Tolerance
    def test_28_price_drop_within_and_beyond_tolerance(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 5, "price": Decimal("1000.00")}])
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 5}])
        inv_ok, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 5, "rate": Decimal("985.00")}])  # -1.5% <= 2%
        m_ok = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_ok.id)
        self.assertEqual(m_ok.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertEqual(m_ok.net_variance, Decimal("-75.00"))

        inv_ok.status = "cancelled"
        inv_ok.save(update_fields=["status"])
        inv_drop, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 5, "rate": Decimal("800.00")}])  # -20% > 2%
        m_drop = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv_drop.id)
        self.assertEqual(m_drop.status, ThreeWayMatch.MatchStatus.PRICE_MISMATCH)
        self.assertEqual(m_drop.price_variance, Decimal("-1000.00"))

    # 29. Item-Level Discount Calculation Net Taxable & GST
    def test_29_item_level_discount_calculation(self):
        po, [poi] = self._make_po(
            items=[{"product": self.prod_b, "qty": 4, "price": Decimal("500.00"), "tax_percent": Decimal("12.00")}],
            discount_amount=Decimal("200.00"),
            tax_percent=Decimal("12.00"),
        )
        grn, _ = self._make_grn(po, [{"po_item": poi, "accepted": 4}])
        # Gross 2000 - 200 item discount = 1800 taxable + 12% GST (216) = 2016
        inv, [ii] = self._make_pinv(
            po,
            [{"product": self.prod_b, "qty": 4, "rate": Decimal("500.00"), "gst_rate": Decimal("12.00"), "discount_amount": "200.00"}],
            total=Decimal("2016.00"),
        )
        inv.metadata = {"line_mappings": {str(ii.id): {"discount_amount": "200.00"}}}
        inv.save(update_fields=["metadata"])
        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        self.assertEqual(m.status, ThreeWayMatch.MatchStatus.MATCHED)

    # 30. Line Identity Fallback Hierarchy via po_item_id
    def test_30_po_item_id_hierarchy_lookup(self):
        po, [poi1, poi2] = self._make_po(items=[
            {"product": self.prod_a, "qty": 3, "price": Decimal("1000.00")},
            {"product": self.prod_a, "qty": 5, "price": Decimal("1100.00")},
        ])
        grn, _ = self._make_grn(po, [
            {"po_item": poi1, "accepted": 3, "unit_cost": Decimal("1000.00")},
            {"po_item": poi2, "accepted": 5, "unit_cost": Decimal("1100.00")},
        ])
        inv, [ii1, ii2] = self._make_pinv(po, [
            {"product": self.prod_a, "qty": 3, "rate": Decimal("1000.00")},
            {"product": self.prod_a, "qty": 5, "rate": Decimal("1100.00")},
        ])
        inv.metadata = {"line_mappings": {str(ii1.id): {"po_item_id": poi1.id}, str(ii2.id): {"po_item_id": poi2.id}}}
        inv.save(update_fields=["metadata"])
        m = ThreeWayMatchingService.perform_match(owner=self.owner, purchase_order_id=po.id, goods_receipt_id=grn.id, supplier_invoice_id=inv.id)
        inv.refresh_from_db()
        self.assertEqual(m.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertEqual(inv.metadata["step11b1_audit"]["lines"][0]["identity_method"], "po_item_id")

    # 31. Multi-GRN HTTP POST Integration via View
    def test_31_multi_grn_http_post_view(self):
        po, [poi] = self._make_po(items=[{"product": self.prod_a, "qty": 10, "price": Decimal("1000.00")}])
        grn1, _ = self._make_grn(po, [{"po_item": poi, "accepted": 4}], status="partially_accepted")
        grn2, _ = self._make_grn(po, [{"po_item": poi, "accepted": 6}], status="accepted")
        inv, _ = self._make_pinv(po, [{"product": self.prod_a, "qty": 10, "rate": Decimal("1000.00")}], inv_no="MULTI-GRN-VIEW")

        self.client.force_login(self.owner)
        resp = self.client.post(
            reverse("procurement:perform_three_way_match"),
            {
                "po_id": str(po.id),
                "grn_id": str(grn1.id),
                "additional_grn_ids": [str(grn2.id)],
                "invoice_id": str(inv.id),
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        m = ThreeWayMatch.objects.get(owner=self.owner, supplier_invoice=inv)
        self.assertEqual(m.status, ThreeWayMatch.MatchStatus.MATCHED)
        self.assertContains(resp, "2 GRNs Merged")

