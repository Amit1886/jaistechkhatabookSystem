"""
Phase 11B-2 Subphase 2: Idempotency, Atomicity & Concurrency Hardening Test Suite.
Covers Gates 2A, 2B, 2C, 2D, and 2E backend endpoints.
"""
from decimal import Decimal
import threading
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import connections
from django.test import TestCase, TransactionTestCase, Client
from django.urls import reverse
from django.utils import timezone

from commerce.models import Order, OrderItem, Product, Stock, Warehouse
from khataapp.models import Party, SupplierAdvanceRefund, SupplierPayment
from khataapp.services.advanced_supplier_payment_service import AdvancedSupplierPaymentService
from ledger.models import LedgerTransaction, StockLedger
from ledger.services.posting import post_invoice, post_return_note, schedule_on_commit
from procurement.grn_workflow_service import GoodsReceiptWorkflowService, ThreeWayMatchingService
from procurement.models import (
    GoodsReceiptItem,
    GoodsReceiptNote,
    PurchaseInvoice,
    PurchaseItem,
    ThreeWayMatch,
)

User = get_user_model()


def _setup_tenant_fixtures(prefix: str):
    cache.delete("core_settings_registry_v1")
    owner = User.objects.create_user(
        username=f"{prefix}_owner",
        email=f"{prefix}_owner@example.com",
        password="Password@123",
    )
    supplier = Party.objects.create(
        owner=owner,
        name=f"{prefix} Supplier",
        party_type="supplier",
    )
    product = Product.objects.create(
        owner=owner,
        name=f"{prefix} Widget",
        sku=f"{prefix.upper()}-SKU-1",
        price=Decimal("100.00"),
    )
    warehouse = Warehouse.objects.create(
        name=f"{prefix} Warehouse",
    )
    stock = Stock.objects.create(warehouse=warehouse, product=product, quantity=0)
    order = Order.objects.create(
        owner=owner,
        party=supplier,
        warehouse=warehouse,
        order_type="PURCHASE",
        status="pending",
        due_amount=Decimal("1000.00"),
    )
    order_item = OrderItem.objects.create(
        order=order,
        product=product,
        qty=10,
        price=Decimal("100.00"),
    )
    return owner, supplier, product, stock, order, order_item


class Subphase2IdempotencyTests(TestCase):
    """Core idempotency, atomicity, immutability, and refund correctness tests."""

    @classmethod
    def setUpTestData(cls):
        (
            cls.owner,
            cls.supplier,
            cls.product,
            cls.stock,
            cls.order,
            cls.order_item,
        ) = _setup_tenant_fixtures("sub2_core")

    def tearDown(self):
        cache.delete("core_settings_registry_v1")

    def test_01_grn_accept_idempotent_on_repeat_call(self):
        grn = GoodsReceiptWorkflowService.create_grn(
            owner=self.owner,
            purchase_order_id=self.order.id,
            challan_number="CH-SUB2-001",
            items_data=[{"po_item_id": self.order_item.id, "received_quantity": Decimal("5.000")}],
        )
        GoodsReceiptWorkflowService.record_inspection(
            owner=self.owner,
            grn_id=grn.id,
            inspection_employee=None,
            inspection_notes="OK",
            inspected_items=[{"item_id": item.id, "accepted_quantity": Decimal("5.000"), "rejected_quantity": Decimal("0.000")} for item in grn.items.all()],
        )
        grn1 = GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=grn.id, authorized_by=self.owner)
        self.assertTrue(grn1.is_stock_posted)
        self.assertFalse(getattr(grn1, "_idempotent_hit", False))

        grn2 = GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=grn.id, authorized_by=self.owner)
        self.assertTrue(getattr(grn2, "_idempotent_hit", False))
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 5)
        self.assertEqual(
            StockLedger.objects.filter(reference_type="procurement.GoodsReceiptNote", reference_id=grn.id).count(),
            1,
        )

    def test_02_three_way_match_approve_and_post_idempotent(self):
        grn = GoodsReceiptWorkflowService.create_grn(
            owner=self.owner,
            purchase_order_id=self.order.id,
            challan_number="CH-SUB2-002",
            items_data=[{"po_item_id": self.order_item.id, "received_quantity": Decimal("4.000")}],
        )
        GoodsReceiptWorkflowService.record_inspection(
            owner=self.owner,
            grn_id=grn.id,
            inspection_employee=None,
            inspection_notes="OK",
            inspected_items=[{"item_id": item.id, "accepted_quantity": Decimal("4.000"), "rejected_quantity": Decimal("0.000")} for item in grn.items.all()],
        )
        GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=grn.id, authorized_by=self.owner)

        inv = PurchaseInvoice.objects.create(
            owner=self.owner,
            supplier=self.supplier,
            order=self.order,
            invoice_number="INV-SUB2-001",
            invoice_date=timezone.now().date(),
            invoice_total=Decimal("400.00"),
            status="draft",
        )
        PurchaseItem.objects.create(
            purchase_invoice=inv,
            product=self.product,
            qty=Decimal("4.000"),
            rate=Decimal("100.00"),
            amount=Decimal("400.00"),
        )
        match = ThreeWayMatchingService.perform_match(
            owner=self.owner,
            purchase_order_id=self.order.id,
            goods_receipt_id=grn.id,
            supplier_invoice_id=inv.id,
        )
        m1 = ThreeWayMatchingService.approve_and_post_financials(
            owner=self.owner,
            match_id=match.id,
            authorized_by=self.owner,
        )
        self.assertTrue(m1.is_posted)
        self.assertFalse(getattr(m1, "_idempotent_hit", False))
        self.assertIsNotNone(m1.ledger_transaction_id)

        m2 = ThreeWayMatchingService.approve_and_post_financials(
            owner=self.owner,
            match_id=match.id,
            authorized_by=self.owner,
        )
        self.assertTrue(getattr(m2, "_idempotent_hit", False))
        self.assertEqual(
            LedgerTransaction.objects.filter(
                reference_type="procurement.PurchaseInvoice",
                reference_id=inv.id,
            ).count(),
            1,
        )

    def test_03_post_invoice_atomic_rollback_when_stock_fails(self):
        from commerce.models import Invoice
        inv = Invoice.objects.create(
            order=self.order,
            amount=Decimal("1000.00"),
        )
        with patch("ledger.services.posting.sync_stock_ledger", side_effect=RuntimeError("Simulated stock failure")):
            with self.assertRaises(RuntimeError):
                post_invoice(inv.id)
        self.assertEqual(
            LedgerTransaction.objects.filter(reference_type="commerce.Invoice", reference_id=inv.id).count(),
            0,
        )

    def test_04_on_commit_failure_records_telemetry(self):
        def _boom():
            raise ValueError("Simulated on_commit failure")

        with patch("ledger.services.posting.record_posting_failure") as mock_rec:
            with self.captureOnCommitCallbacks(execute=True):
                schedule_on_commit(_boom, label="test_boom")
            mock_rec.assert_called_once()

    def test_05_supplier_payment_approve_idempotent_and_single_gl(self):
        payment = AdvancedSupplierPaymentService.process_single_payment(
            order=self.order,
            amount=Decimal("200.00"),
            payment_mode="bank",
            requires_approval=True,
            idempotency_key="SP-KEY-001",
        )
        self.assertEqual(payment.status, "pending_approval")

        # Duplicate idempotency key returns same payment
        dup = AdvancedSupplierPaymentService.process_single_payment(
            order=self.order,
            amount=Decimal("200.00"),
            payment_mode="bank",
            requires_approval=True,
            idempotency_key="SP-KEY-001",
        )
        self.assertEqual(dup.id, payment.id)

        approved = AdvancedSupplierPaymentService.approve_supplier_payment(payment, self.owner)
        self.assertEqual(approved.status, "completed")
        self.order.refresh_from_db()
        self.assertEqual(self.order.due_amount, Decimal("800.00"))

        with self.assertRaises(ValueError):
            AdvancedSupplierPaymentService.approve_supplier_payment(approved, self.owner)

    def test_06_create_supplier_advance_and_two_partial_refunds_unique_gl(self):
        adv = AdvancedSupplierPaymentService.create_supplier_advance(
            supplier=self.supplier,
            amount=Decimal("500.00"),
            payment_mode="bank",
            user=self.owner,
            idempotency_key="ADV-KEY-001",
        )
        self.assertEqual(adv.advance_balance, Decimal("500.00"))
        self.assertEqual(
            LedgerTransaction.objects.filter(
                reference_type="khataapp.SupplierPayment",
                reference_id=adv.id,
            ).count(),
            1,
        )

        # Partial refund #1
        r1 = AdvancedSupplierPaymentService.record_advance_refund(
            advance=adv,
            amount=Decimal("150.00"),
            refund_mode="bank",
            user=self.owner,
            idempotency_key="REF-KEY-1",
        )
        # Same idempotency key returns same refund
        r1_dup = AdvancedSupplierPaymentService.record_advance_refund(
            advance=adv,
            amount=Decimal("150.00"),
            refund_mode="bank",
            user=self.owner,
            idempotency_key="REF-KEY-1",
        )
        self.assertEqual(r1.id, r1_dup.id)

        # Partial refund #2 against SAME advance must create a SECOND distinct GL voucher!
        r2 = AdvancedSupplierPaymentService.record_advance_refund(
            advance=adv,
            amount=Decimal("100.00"),
            refund_mode="cash",
            user=self.owner,
            idempotency_key="REF-KEY-2",
        )
        self.assertNotEqual(r1.gl_voucher_id, r2.gl_voucher_id)
        self.assertEqual(
            LedgerTransaction.objects.filter(
                reference_type="khataapp.SupplierPaymentRefund",
                reference_id__in=[r1.id, r2.id],
            ).count(),
            2,
        )
        adv.refresh_from_db()
        self.assertEqual(adv.advance_balance, Decimal("250.00"))

    def test_07_posted_record_immutability_blocks_mutation_and_delete(self):
        grn = GoodsReceiptWorkflowService.create_grn(
            owner=self.owner,
            purchase_order_id=self.order.id,
            challan_number="CH-SUB2-007",
            items_data=[{"po_item_id": self.order_item.id, "received_quantity": Decimal("2.000")}],
        )
        GoodsReceiptWorkflowService.record_inspection(
            owner=self.owner,
            grn_id=grn.id,
            inspection_employee=None,
            inspection_notes="OK",
            inspected_items=[{"item_id": item.id, "accepted_quantity": Decimal("2.000"), "rejected_quantity": Decimal("0.000")} for item in grn.items.all()],
        )
        GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=grn.id, authorized_by=self.owner)

        grn.notes = "Tampered after stock post"
        with self.assertRaises(ValidationError):
            grn.save()

        with self.assertRaises(ValidationError):
            grn.delete()


class Subphase2ConcurrencyTests(TransactionTestCase):
    """Multi-threaded SQLite concurrency tests verifying single-winner locking."""

    def setUp(self):
        (
            self.owner,
            self.supplier,
            self.product,
            self.stock,
            self.order,
            self.order_item,
        ) = _setup_tenant_fixtures("sub2_conc")

    def tearDown(self):
        cache.delete("core_settings_registry_v1")
        connections.close_all()

    def test_concurrent_grn_accept_only_one_posts_stock(self):
        grn = GoodsReceiptWorkflowService.create_grn(
            owner=self.owner,
            purchase_order_id=self.order.id,
            challan_number="CH-SUB2-CONC",
            items_data=[{"po_item_id": self.order_item.id, "received_quantity": Decimal("3.000")}],
        )
        GoodsReceiptWorkflowService.record_inspection(
            owner=self.owner,
            grn_id=grn.id,
            inspection_employee=None,
            inspection_notes="OK",
            inspected_items=[{"item_id": item.id, "accepted_quantity": Decimal("3.000"), "rejected_quantity": Decimal("0.000")} for item in grn.items.all()],
        )
        results = []
        errors = []
        barrier = threading.Barrier(2)

        def _worker():
            try:
                barrier.wait(timeout=5)
                res = GoodsReceiptWorkflowService.accept_grn(owner=self.owner, grn_id=grn.id, authorized_by=self.owner)
                results.append(bool(getattr(res, "_idempotent_hit", False)))
            except Exception as exc:
                errors.append(exc)
            finally:
                connections.close_all()

        t1 = threading.Thread(target=_worker)
        t2 = threading.Thread(target=_worker)
        t1.start()
        t2.start()
        t1.join(timeout=15)
        t2.join(timeout=15)

        self.assertEqual(errors, [])
        self.assertEqual(sorted(results), [False, True])
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 3)
