"""
Phase 11B-2 Subphase 1 Automated Verification Suite — Single GL / Stock Posting Ownership.

Strictly tests Subphase 1 ownership boundaries:
- GRN acceptance (`GoodsReceiptWorkflowService.accept_grn`) owns physical Stock IN ONLY (0 GL voucher).
- PurchaseInvoice match approval (`ThreeWayMatchingService.approve_and_post_financials`) owns Financial GL ONLY (0 Stock IN).
- Legacy `post_invoice` safely skips Step 10/11-governed Purchase Orders (GRN / PurchaseInvoice / PurchaseDraft)
  while preserving standalone legacy Commerce Purchases and all Sales Invoices.
- Automation `approve_purchase_draft` routes via PurchaseInvoice(DRAFT) without auto-creating `commerce.Invoice`.
- Cross-tenant isolation across posting services and UI views.
- UI view feedback (`grn_accept`, `post_match_financials`): 0-accepted GRN warning, repeat POST idempotent info toast,
  Hinglish ownership banners, and zero duplicate LedgerTransaction/StockLedger creation.
"""

import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from commerce.models import Invoice, Order, OrderItem, Product, Warehouse
from core_settings.services import sync_settings_registry
from khataapp.models import Party, SupplierPayment
from ledger.models import LedgerTransaction, ReturnNote, StockLedger
from ledger.services.posting import post_invoice
from procurement.automation_engine import approve_purchase_draft
from procurement.grn_workflow_service import GoodsReceiptWorkflowService, ThreeWayMatchingService
from procurement.models import (
    AITrainingLog,
    GoodsReceiptItem,
    GoodsReceiptNote,
    ProductBatch,
    PurchaseDraft,
    PurchaseDraftItem,
    PurchaseInvoice,
    PurchaseItem,
    ThreeWayMatch,
)

User = get_user_model()


class Step11B2Subphase1OwnershipTests(TestCase):
    """Comprehensive tests for Phase 11B-2 Subphase 1 single posting ownership."""

    @classmethod
    def setUpTestData(cls):
        cache.delete("core_settings_registry_v1")
        sync_settings_registry()

    @classmethod
    def tearDownClass(cls):
        cache.delete("core_settings_registry_v1")
        super().tearDownClass()

    def setUp(self):
        uid = uuid.uuid4().hex[:8]
        self.owner = User.objects.create_user(
            username=f"own_u1_{uid}",
            email=f"own_u1_{uid}@example.com",
            password="Password123!",
            is_staff=True,
        )
        self.other_owner = User.objects.create_user(
            username=f"own_u2_{uid}",
            email=f"own_u2_{uid}@example.com",
            password="Password123!",
            is_staff=True,
        )
        self.warehouse = Warehouse.objects.create(name=f"Sub1 WH {uid}", location="Delhi")
        self.other_warehouse = Warehouse.objects.create(name=f"Sub1 Other WH {uid}", location="Mumbai")

        self.supplier = Party.objects.create(
            owner=self.owner,
            name="Apex Bharat Suppliers",
            party_type="supplier",
            mobile="9811112222",
        )
        self.customer = Party.objects.create(
            owner=self.owner,
            name="Retail Mart Customer",
            party_type="customer",
            mobile="9811113333",
        )
        self.other_supplier = Party.objects.create(
            owner=self.other_owner,
            name="Other Tenant Supplier",
            party_type="supplier",
            mobile="9811114444",
        )

        self.prod = Product.objects.create(
            owner=self.owner,
            name="Steel Rod 10mm",
            sku=f"ROD-{uid}",
            price=Decimal("500.00"),
            unit="pcs",
            gst_rate=Decimal("18.00"),
            stock=Decimal("50.00"),
        )
        self.other_prod = Product.objects.create(
            owner=self.other_owner,
            name="Other Steel Rod",
            sku=f"OROD-{uid}",
            price=Decimal("500.00"),
            unit="pcs",
            gst_rate=Decimal("18.00"),
            stock=Decimal("20.00"),
        )

    def _make_po(self, *, owner=None, party=None, order_type="PURCHASE", qty=Decimal("10.000"),
                 price=Decimal("500.00"), tax_percent=Decimal("18.00"), product=None):
        owner = owner or self.owner
        party = party or (self.supplier if order_type == "PURCHASE" else self.customer)
        product = product or (self.prod if owner == self.owner else self.other_prod)
        warehouse = self.warehouse if owner == self.owner else self.other_warehouse
        po = Order.objects.create(
            owner=owner,
            party=party,
            warehouse=warehouse,
            order_type=order_type,
            status="accepted" if order_type == "PURCHASE" else "confirmed",
            invoice_number=f"{'PO' if order_type == 'PURCHASE' else 'SO'}-{uuid.uuid4().hex[:6].upper()}",
            tax_percent=tax_percent,
        )
        poi = OrderItem.objects.create(
            order=po,
            product=product,
            qty=int(qty),
            price=price,
            tax_percent=tax_percent,
        )
        return po, poi

    def _make_grn(self, po, poi, *, accepted=Decimal("10.000"), rejected=Decimal("0.000"),
                  status="inspected", is_stock_posted=False):
        grn = GoodsReceiptNote.objects.create(
            owner=po.owner,
            grn_number=f"GRN-{uuid.uuid4().hex[:8].upper()}",
            purchase_order=po,
            supplier=po.party,
            warehouse=po.warehouse or self.warehouse,
            status=status,
            is_stock_posted=is_stock_posted,
        )
        gi = GoodsReceiptItem.objects.create(
            grn=grn,
            po_item=poi,
            product=poi.product,
            ordered_quantity=Decimal(str(poi.qty)),
            received_quantity=accepted + rejected,
            accepted_quantity=accepted,
            rejected_quantity=rejected,
            unit_cost=poi.price,
        )
        return grn, gi

    def _make_pinv(self, po, *, qty=Decimal("10.000"), rate=Decimal("500.00"), gst_rate=Decimal("18.00")):
        sub = qty * rate
        total = (sub + (sub * gst_rate / Decimal("100.00"))).quantize(Decimal("0.01"))
        pinv = PurchaseInvoice.objects.create(
            owner=po.owner,
            supplier=po.party,
            order=po,
            invoice_number=f"PB-{uuid.uuid4().hex[:6].upper()}",
            invoice_date=timezone.localdate(),
            invoice_total=total,
            status=PurchaseInvoice.Status.DRAFT,
        )
        pi = PurchaseItem.objects.create(
            purchase_invoice=pinv,
            product=po.items.first().product,
            qty=qty,
            rate=rate,
            gst_rate=gst_rate,
            amount=total,
        )
        return pinv, pi

    # 1. GRN acceptance -> Physical Stock IN ONLY (Zero GL)
    def test_01_grn_accept_posts_physical_stock_only_zero_gl(self):
        po, poi = self._make_po(qty=10, price=Decimal("500.00"))
        grn, _ = self._make_grn(po, poi, accepted=Decimal("8.000"), rejected=Decimal("2.000"))

        gl_before = LedgerTransaction.objects.filter(owner=self.owner).count()
        stock_before = StockLedger.objects.filter(owner=self.owner).count()

        accepted_grn = GoodsReceiptWorkflowService.accept_grn(
            owner=self.owner,
            grn_id=grn.id,
            authorized_by=self.owner,
        )

        self.assertTrue(accepted_grn.is_stock_posted)
        self.assertEqual(accepted_grn.status, GoodsReceiptNote.Status.PARTIALLY_ACCEPTED)
        self.assertEqual(LedgerTransaction.objects.filter(owner=self.owner).count(), gl_before)
        self.assertEqual(StockLedger.objects.filter(owner=self.owner).count(), stock_before + 1)

        sl = StockLedger.objects.get(
            owner=self.owner,
            reference_type="procurement.GoodsReceiptNote",
            reference_id=grn.id,
        )
        self.assertEqual(sl.movement, StockLedger.Movement.IN)
        self.assertEqual(sl.quantity_in, Decimal("8.00"))
        self.assertEqual(
            ProductBatch.objects.filter(owner=self.owner, grn=grn).first().available_quantity,
            Decimal("8.00"),
        )

    # 2. PurchaseInvoice Match Approval -> Financial GL ONLY (Zero Stock IN)
    def test_02_purchase_invoice_approval_posts_financial_gl_only_zero_stock(self):
        po, poi = self._make_po(qty=10, price=Decimal("500.00"))
        grn, _ = self._make_grn(po, poi, accepted=Decimal("10.000"))
        GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=grn.id, authorized_by=self.owner)

        pinv, _ = self._make_pinv(po, qty=Decimal("10.000"), rate=Decimal("500.00"))
        match = ThreeWayMatchingService.perform_match(
            owner=self.owner,
            purchase_order_id=po.id,
            goods_receipt_id=grn.id,
            supplier_invoice_id=pinv.id,
        )
        self.assertEqual(match.status, ThreeWayMatch.MatchStatus.MATCHED)

        stock_before = StockLedger.objects.filter(owner=self.owner).count()
        gl_before = LedgerTransaction.objects.filter(owner=self.owner).count()

        posted_match = ThreeWayMatchingService.approve_and_post_financials(
            owner=self.owner,
            match_id=match.id,
            authorized_by=self.owner,
        )
        pinv.refresh_from_db()

        self.assertTrue(posted_match.is_posted)
        self.assertEqual(pinv.status, "approved")
        self.assertEqual(StockLedger.objects.filter(owner=self.owner).count(), stock_before)
        self.assertEqual(LedgerTransaction.objects.filter(owner=self.owner).count(), gl_before + 1)

        txn = LedgerTransaction.objects.get(
            owner=self.owner,
            reference_type="procurement.PurchaseInvoice",
            reference_id=pinv.id,
        )
        self.assertEqual(txn.id, posted_match.ledger_transaction_id)
        self.assertEqual(txn.total_debit, txn.total_credit)
        self.assertEqual(txn.total_debit, pinv.invoice_total)

    # 3. Commerce Invoice signal + post_invoice skips Step 10/11 PO linked to GRN
    def test_03_post_invoice_skips_gl_and_stock_when_po_has_grn(self):
        po, poi = self._make_po(qty=5, price=Decimal("400.00"))
        self._make_grn(po, poi, accepted=Decimal("5.000"))

        with self.captureOnCommitCallbacks(execute=True):
            inv = Invoice.objects.create(order=po)

        # Explicitly re-invoke post_invoice as well
        post_invoice(inv.id)

        self.assertEqual(
            LedgerTransaction.objects.filter(reference_type="commerce.Invoice", reference_id=inv.id).count(),
            0,
        )
        self.assertEqual(
            StockLedger.objects.filter(reference_type="commerce.Invoice", reference_id=inv.id).count(),
            0,
        )

    # 4. post_invoice skips when PO has linked PurchaseInvoice
    def test_04_post_invoice_skips_when_po_has_purchase_invoice(self):
        po, _ = self._make_po(qty=5, price=Decimal("400.00"))
        self._make_pinv(po, qty=Decimal("5.000"), rate=Decimal("400.00"))

        with self.captureOnCommitCallbacks(execute=True):
            inv = Invoice.objects.create(order=po)
        post_invoice(inv.id)

        self.assertEqual(
            LedgerTransaction.objects.filter(reference_type="commerce.Invoice", reference_id=inv.id).count(),
            0,
        )
        self.assertEqual(
            StockLedger.objects.filter(reference_type="commerce.Invoice", reference_id=inv.id).count(),
            0,
        )

    # 5. post_invoice skips when PO has linked PurchaseDraft
    def test_05_post_invoice_skips_when_po_has_purchase_draft(self):
        po, _ = self._make_po(qty=5, price=Decimal("400.00"))
        PurchaseDraft.objects.create(
            owner=self.owner,
            supplier=self.supplier,
            invoice_number="DRF-OWN-1",
            total_amount=Decimal("2000.00"),
            status=PurchaseDraft.Status.APPROVED,
            created_order=po,
        )

        with self.captureOnCommitCallbacks(execute=True):
            inv = Invoice.objects.create(order=po)
        post_invoice(inv.id)

        self.assertEqual(
            LedgerTransaction.objects.filter(reference_type="commerce.Invoice", reference_id=inv.id).count(),
            0,
        )
        self.assertEqual(
            StockLedger.objects.filter(reference_type="commerce.Invoice", reference_id=inv.id).count(),
            0,
        )

    # 6. Automation approve_purchase_draft creates PurchaseInvoice(DRAFT) & ZERO commerce.Invoice / GL / Stock
    def test_06_approve_purchase_draft_routes_to_purchase_invoice_without_commerce_invoice(self):
        draft = PurchaseDraft.objects.create(
            owner=self.owner,
            supplier=self.supplier,
            supplier_name=self.supplier.name,
            invoice_number=f"AUTO-{uuid.uuid4().hex[:6].upper()}",
            invoice_date=timezone.localdate(),
            subtotal_amount=Decimal("2500.00"),
            tax_amount=Decimal("450.00"),
            total_amount=Decimal("2950.00"),
            gst_rate=Decimal("18.00"),
            status=PurchaseDraft.Status.VALIDATED,
        )
        PurchaseDraftItem.objects.create(
            draft=draft,
            line_no=1,
            raw_name=self.prod.name,
            matched_product=self.prod,
            quantity=Decimal("5.000"),
            unit="pcs",
            rate=Decimal("500.00"),
            gst_rate=Decimal("18.00"),
            amount=Decimal("2950.00"),
        )

        gl_before = LedgerTransaction.objects.filter(owner=self.owner).count()
        stock_before = StockLedger.objects.filter(owner=self.owner).count()

        with self.captureOnCommitCallbacks(execute=True):
            order = approve_purchase_draft(draft=draft, auto_approved=True, approved_by=self.owner)

        draft.refresh_from_db()
        self.assertEqual(order.order_type, "PURCHASE")
        self.assertEqual(draft.status, PurchaseDraft.Status.POSTED)
        self.assertEqual(draft.created_order_id, order.id)
        # No commerce.Invoice auto-created
        self.assertEqual(Invoice.objects.filter(order=order).count(), 0)
        # Linked PurchaseInvoice created in DRAFT status for Step 11 3-Way Match verification
        pinv = PurchaseInvoice.objects.get(owner=self.owner, order=order)
        self.assertEqual(pinv.status, PurchaseInvoice.Status.DRAFT)
        self.assertEqual(pinv.invoice_number, draft.invoice_number)
        self.assertEqual(pinv.items.count(), 1)
        self.assertTrue(pinv.metadata.get("auto_approved"))
        self.assertEqual(pinv.metadata.get("routing"), "step11_purchase_invoice_verification")
        # Zero premature GL or Stock
        self.assertEqual(LedgerTransaction.objects.filter(owner=self.owner).count(), gl_before)
        self.assertEqual(StockLedger.objects.filter(owner=self.owner).count(), stock_before)

        log = AITrainingLog.objects.filter(
            owner=self.owner,
            reference_type="procurement.PurchaseDraft",
            reference_id=draft.id,
        ).first()
        self.assertIsNotNone(log)
        self.assertIsNone(log.payload.get("invoice_id"))
        self.assertEqual(log.payload.get("purchase_invoice_id"), pinv.id)

    # 7. Standalone legacy Commerce PURCHASE (no GRN / PurchaseInvoice / PurchaseDraft) STILL works
    def test_07_legacy_standalone_commerce_purchase_invoice_still_posts(self):
        po, _ = self._make_po(order_type="PURCHASE", qty=4, price=Decimal("250.00"))
        gl_before = LedgerTransaction.objects.filter(owner=self.owner).count()
        stock_before = StockLedger.objects.filter(owner=self.owner).count()

        with self.captureOnCommitCallbacks(execute=True):
            inv = Invoice.objects.create(order=po)

        self.assertEqual(LedgerTransaction.objects.filter(owner=self.owner).count(), gl_before + 1)
        self.assertEqual(StockLedger.objects.filter(owner=self.owner).count(), stock_before + 1)
        self.assertTrue(
            LedgerTransaction.objects.filter(
                owner=self.owner,
                reference_type="commerce.Invoice",
                reference_id=inv.id,
            ).exists()
        )
        self.assertTrue(
            StockLedger.objects.filter(
                owner=self.owner,
                reference_type="commerce.Invoice",
                reference_id=inv.id,
                movement=StockLedger.Movement.IN,
            ).exists()
        )

    # 8. Sales Invoices continue normal GL + Stock OUT posting
    def test_08_sales_invoice_gl_and_stock_posting_preserved(self):
        so, _ = self._make_po(order_type="SALE", qty=3, price=Decimal("600.00"))
        with self.captureOnCommitCallbacks(execute=True):
            inv = Invoice.objects.create(order=so)

        self.assertTrue(
            LedgerTransaction.objects.filter(
                owner=self.owner,
                voucher_type=LedgerTransaction.VoucherType.SALES_INVOICE,
                reference_type="commerce.Invoice",
                reference_id=inv.id,
            ).exists()
        )
        self.assertTrue(
            StockLedger.objects.filter(
                owner=self.owner,
                reference_type="commerce.Invoice",
                reference_id=inv.id,
                movement=StockLedger.Movement.OUT,
                quantity_out=Decimal("3.00"),
            ).exists()
        )

    # 9. Cross-tenant ownership isolation & invalid state guards
    def test_09_cross_tenant_ownership_isolation_across_posting_paths(self):
        # Cross-owner supplier/PO inside GRN -> ValidationError on accept_grn
        po, poi = self._make_po(qty=4, price=Decimal("300.00"))
        bad_grn = GoodsReceiptNote.objects.create(
            owner=self.owner,
            grn_number=f"GRN-BAD-{uuid.uuid4().hex[:5].upper()}",
            purchase_order=po,
            supplier=self.other_supplier,
            warehouse=self.warehouse,
            status="inspected",
            is_stock_posted=False,
        )
        GoodsReceiptItem.objects.create(
            grn=bad_grn,
            po_item=poi,
            product=self.prod,
            ordered_quantity=Decimal("4.000"),
            received_quantity=Decimal("4.000"),
            accepted_quantity=Decimal("4.000"),
            unit_cost=Decimal("300.00"),
        )
        with self.assertRaises(ValidationError):
            GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=bad_grn.id, authorized_by=self.owner)

        # Cancelled PurchaseInvoice cannot be posted financially
        grn, _ = self._make_grn(po, poi, accepted=Decimal("4.000"))
        GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=grn.id, authorized_by=self.owner)
        pinv, _ = self._make_pinv(po, qty=Decimal("4.000"), rate=Decimal("300.00"))
        match = ThreeWayMatchingService.perform_match(
            owner=self.owner,
            purchase_order_id=po.id,
            goods_receipt_id=grn.id,
            supplier_invoice_id=pinv.id,
        )
        pinv.status = PurchaseInvoice.Status.DUPLICATE
        pinv.save(update_fields=["status"])
        with self.assertRaises(ValidationError):
            ThreeWayMatchingService.approve_and_post_financials(
                owner=self.owner,
                match_id=match.id,
                authorized_by=self.owner,
            )

        # Cross-owner party on commerce order -> post_invoice skips safely
        bad_so = Order.objects.create(
            owner=self.owner,
            party=self.other_supplier,
            warehouse=self.warehouse,
            order_type="PURCHASE",
            status="accepted",
        )
        OrderItem.objects.create(order=bad_so, product=self.prod, qty=2, price=Decimal("100.00"))
        with self.captureOnCommitCallbacks(execute=True):
            bad_inv = Invoice.objects.create(order=bad_so)
        post_invoice(bad_inv.id)
        self.assertEqual(
            LedgerTransaction.objects.filter(reference_type="commerce.Invoice", reference_id=bad_inv.id).count(),
            0,
        )

    # 10. UI Views (`grn_accept`, `post_match_financials`): 0-accepted rejection feedback, repeat-POST & tenant 404
    def test_10_ui_views_grn_accept_zero_accepted_and_repeat_post_match_messages(self):
        self.client.force_login(self.owner)

        # 10a: 0-accepted GRN should reject cleanly with warning/error banner, NOT false success toast
        po_rej, poi_rej = self._make_po(qty=5, price=Decimal("200.00"))
        grn_rej, _ = self._make_grn(po_rej, poi_rej, accepted=Decimal("0.000"), rejected=Decimal("5.000"))
        resp_rej = self.client.post(reverse("procurement:grn_accept", args=[grn_rej.id]), follow=True)
        self.assertEqual(resp_rej.status_code, 200)
        grn_rej.refresh_from_db()
        self.assertEqual(grn_rej.status, GoodsReceiptNote.Status.REJECTED)
        self.assertFalse(grn_rej.is_stock_posted)
        self.assertContains(resp_rej, "grnRejectedNotice")
        self.assertNotContains(resp_rej, "Physical stock posted to Warehouse")

        # 10b: Valid inspected GRN -> detail shows Hinglish modal + accept posts Stock IN (0 GL)
        po, poi = self._make_po(qty=6, price=Decimal("500.00"))
        grn, _ = self._make_grn(po, poi, accepted=Decimal("6.000"))
        resp_detail = self.client.get(reverse("procurement:grn_detail", args=[grn.id]))
        self.assertEqual(resp_detail.status_code, 200)
        self.assertContains(resp_detail, "grnAcceptConfirmModal")
        self.assertContains(resp_detail, "Sirf Physical Stock IN")

        resp_accept = self.client.post(reverse("procurement:grn_accept", args=[grn.id]), follow=True)
        self.assertEqual(resp_accept.status_code, 200)
        self.assertContains(resp_accept, "Physical Stock IN Complete")
        self.assertContains(resp_accept, "grnStockPostedNotice")
        self.assertEqual(StockLedger.objects.filter(owner=self.owner, reference_id=grn.id).count(), 1)
        self.assertEqual(LedgerTransaction.objects.filter(owner=self.owner).count(), 0)

        # Repeat POST -> idempotent info toast, no extra StockLedger
        resp_repeat_grn = self.client.post(reverse("procurement:grn_accept", args=[grn.id]), follow=True)
        self.assertEqual(resp_repeat_grn.status_code, 200)
        self.assertContains(resp_repeat_grn, "already posted")
        self.assertEqual(StockLedger.objects.filter(owner=self.owner, reference_id=grn.id).count(), 1)

        # 10c: Match detail + post_match_financials
        pinv, _ = self._make_pinv(po, qty=Decimal("6.000"), rate=Decimal("500.00"))
        match = ThreeWayMatchingService.perform_match(
            owner=self.owner,
            purchase_order_id=po.id,
            goods_receipt_id=grn.id,
            supplier_invoice_id=pinv.id,
        )
        resp_mdetail = self.client.get(reverse("procurement:match_detail", args=[match.id]))
        self.assertEqual(resp_mdetail.status_code, 200)
        self.assertContains(resp_mdetail, "postFinancialsModal")
        self.assertContains(resp_mdetail, "Sirf Financial GL Voucher Posting")

        stock_before = StockLedger.objects.filter(owner=self.owner).count()
        resp_post = self.client.post(reverse("procurement:post_match_financials", args=[match.id]), follow=True)
        self.assertEqual(resp_post.status_code, 200)
        self.assertContains(resp_post, "matchFinancialPostedCard")
        self.assertEqual(StockLedger.objects.filter(owner=self.owner).count(), stock_before)
        self.assertEqual(LedgerTransaction.objects.filter(owner=self.owner).count(), 1)

        # Repeat POST -> idempotent info toast, still only 1 GL voucher
        resp_repeat_fin = self.client.post(reverse("procurement:post_match_financials", args=[match.id]), follow=True)
        self.assertEqual(resp_repeat_fin.status_code, 200)
        self.assertContains(resp_repeat_fin, "already posted")
        self.assertEqual(LedgerTransaction.objects.filter(owner=self.owner).count(), 1)

        # 10d: Tenant B blocked with 404 on Tenant A endpoints
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(reverse("procurement:grn_detail", args=[grn.id])).status_code, 404)
        self.assertEqual(self.client.post(reverse("procurement:grn_accept", args=[grn.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("procurement:match_detail", args=[match.id])).status_code, 404)
        self.assertEqual(self.client.post(reverse("procurement:post_match_financials", args=[match.id])).status_code, 404)

    # 11. End-to-End Step 11 Ownership Atomic Counts & Non-Mutation of SupplierPayment / ReturnNote
    def test_11_non_mutation_of_unrelated_ledgers_and_atomic_counts(self):
        before_pay = SupplierPayment.objects.count()
        before_ret = ReturnNote.objects.count()

        draft = PurchaseDraft.objects.create(
            owner=self.owner,
            supplier=self.supplier,
            supplier_name=self.supplier.name,
            invoice_number=f"E2E-{uuid.uuid4().hex[:6].upper()}",
            invoice_date=timezone.localdate(),
            subtotal_amount=Decimal("5000.00"),
            tax_amount=Decimal("900.00"),
            total_amount=Decimal("5900.00"),
            gst_rate=Decimal("18.00"),
            status=PurchaseDraft.Status.VALIDATED,
        )
        PurchaseDraftItem.objects.create(
            draft=draft,
            line_no=1,
            raw_name=self.prod.name,
            matched_product=self.prod,
            quantity=Decimal("10.000"),
            unit="pcs",
            rate=Decimal("500.00"),
            gst_rate=Decimal("18.00"),
            amount=Decimal("5900.00"),
        )

        with self.captureOnCommitCallbacks(execute=True):
            po = approve_purchase_draft(draft=draft, auto_approved=False, approved_by=self.owner)

        pinv = PurchaseInvoice.objects.get(owner=self.owner, order=po)
        poi = po.items.first()
        grn, _ = self._make_grn(po, poi, accepted=Decimal("10.000"))

        GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=grn.id, authorized_by=self.owner)
        match = ThreeWayMatchingService.perform_match(
            owner=self.owner,
            purchase_order_id=po.id,
            goods_receipt_id=grn.id,
            supplier_invoice_id=pinv.id,
        )
        ThreeWayMatchingService.approve_and_post_financials(
            owner=self.owner,
            match_id=match.id,
            authorized_by=self.owner,
        )

        self.assertEqual(Invoice.objects.filter(order=po).count(), 0)
        self.assertEqual(StockLedger.objects.filter(owner=self.owner).count(), 1)
        self.assertEqual(LedgerTransaction.objects.filter(owner=self.owner).count(), 1)
        self.assertEqual(SupplierPayment.objects.count(), before_pay)
        self.assertEqual(ReturnNote.objects.count(), before_ret)

    # 12. ProductBatch & double-call ownership safety
    def test_12_product_batch_and_repeat_service_call_no_duplicate_effect(self):
        po, poi = self._make_po(qty=12, price=Decimal("500.00"))
        grn, _ = self._make_grn(po, poi, accepted=Decimal("12.000"))
        GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=grn.id, authorized_by=self.owner)
        GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=grn.id, authorized_by=self.owner)

        self.assertEqual(
            StockLedger.objects.filter(
                owner=self.owner,
                reference_type="procurement.GoodsReceiptNote",
                reference_id=grn.id,
            ).count(),
            1,
        )
        self.assertEqual(ProductBatch.objects.filter(owner=self.owner, grn=grn).count(), 1)

        pinv, _ = self._make_pinv(po, qty=Decimal("12.000"), rate=Decimal("500.00"))
        match = ThreeWayMatchingService.perform_match(
            owner=self.owner,
            purchase_order_id=po.id,
            goods_receipt_id=grn.id,
            supplier_invoice_id=pinv.id,
        )
        ThreeWayMatchingService.approve_and_post_financials(
            owner=self.owner,
            match_id=match.id,
            authorized_by=self.owner,
        )
        ThreeWayMatchingService.approve_and_post_financials(
            owner=self.owner,
            match_id=match.id,
            authorized_by=self.owner,
        )

        self.assertEqual(
            LedgerTransaction.objects.filter(
                owner=self.owner,
                reference_type="procurement.PurchaseInvoice",
                reference_id=pinv.id,
            ).count(),
            1,
        )
        self.assertEqual(
            StockLedger.objects.filter(
                owner=self.owner,
                reference_type="procurement.GoodsReceiptNote",
                reference_id=grn.id,
            ).count(),
            1,
        )
