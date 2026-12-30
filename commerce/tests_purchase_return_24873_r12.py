from decimal import Decimal
import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from commerce.models import Order, OrderItem, Product, PurchaseReturn, Warehouse
from commerce.services.purchase_returns import (
    approve_purchase_return,
    cancel_purchase_return,
    create_purchase_return,
    post_purchase_return_ledger,
    post_purchase_return_stock,
    submit_purchase_return,
)
from khataapp.models import Party
from ledger.models import LedgerTransaction, StockLedger

User = get_user_model()


class PurchaseReturnR12Tests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="pr_owner", email="pr_owner@example.com", password="pw", is_superuser=True, is_staff=True)
        self.other_owner = User.objects.create_user(username="pr_other", email="pr_other@example.com", password="pw")
        self.supplier = Party.objects.create(owner=self.owner, name="PR Supplier", mobile="6666660001")
        self.product = Product.objects.create(owner=self.owner, name="Raw Mat PR", price=Decimal("100.00"), stock=15)
        self.warehouse = Warehouse.objects.create(name="Main PR WH")
        self.order = Order.objects.create(owner=self.owner, party=self.supplier, status="confirmed")
        OrderItem.objects.create(order=self.order, product=self.product, qty=5, price=Decimal("100.00"))

    def test_partial_return_and_excess_qty_rejection(self):
        pr1 = create_purchase_return(
            owner=self.owner,
            party=self.supplier,
            product=self.product,
            order=self.order,
            qty=Decimal("3.00"),
            amount=Decimal("300.00"),
            reason="Partial supplier return",
        )
        self.assertEqual(pr1.status, "draft")

        with self.assertRaises(ValidationError):
            create_purchase_return(
                owner=self.owner,
                party=self.supplier,
                product=self.product,
                order=self.order,
                qty=Decimal("3.00"),
                amount=Decimal("200.00"),
                reason="Excess qty",
            )

    def test_approval_posts_stock_out_and_supplier_ledger_and_reversal(self):
        pr = create_purchase_return(
            owner=self.owner,
            party=self.supplier,
            product=self.product,
            order=self.order,
            qty=Decimal("2.00"),
            amount=Decimal("200.00"),
            reason="Defective batch",
        )
        submit_purchase_return(pr, self.owner)
        pr, stock_entry, gl_txn = approve_purchase_return(pr, self.owner, warehouse=self.warehouse)
        self.assertEqual(pr.status, "approved")
        self.assertEqual(stock_entry.movement, StockLedger.Movement.OUT)
        self.assertEqual(stock_entry.quantity_out, Decimal("2.00"))
        self.assertEqual(stock_entry.warehouse_id, self.warehouse.id)
        self.assertEqual(gl_txn.voucher_type, LedgerTransaction.VoucherType.DEBIT_NOTE)
        self.assertEqual(gl_txn.total_debit, Decimal("200.00"))
        self.assertEqual(gl_txn.total_credit, Decimal("200.00"))

        # Idempotent re-post
        self.assertEqual(post_purchase_return_stock(pr, warehouse=self.warehouse).id, stock_entry.id)
        self.assertEqual(post_purchase_return_ledger(pr).id, gl_txn.id)

        # Product.stock was NOT mutated directly
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 15)

        # Cancel creates both StockLedger IN reversal and LedgerTransaction reversal
        cancel_purchase_return(pr, self.owner, reason="Cancelled")
        pr.refresh_from_db()
        self.assertEqual(pr.status, "cancelled")
        self.assertTrue(
            StockLedger.objects.filter(
                owner=self.owner,
                reference_type="PurchaseReturnReversal",
                reference_id=pr.id,
                movement=StockLedger.Movement.IN,
                quantity_in=Decimal("2.00"),
            ).exists()
        )
        self.assertTrue(
            LedgerTransaction.objects.filter(
                owner=self.owner,
                reference_type="PurchaseReturnReversal",
                reference_id=pr.id,
            ).exists()
        )

    def test_tenant_isolation_views_api_and_pdf_print(self):
        pr = create_purchase_return(
            owner=self.owner,
            party=self.supplier,
            product=self.product,
            order=self.order,
            qty=Decimal("1.00"),
            amount=Decimal("100.00"),
            reason="Damaged",
        )
        self.client.force_login(self.other_owner)
        self.assertIn(self.client.get(reverse("commerce:purchase_return_detail", args=[pr.id])).status_code, (302, 404))
        self.assertIn(self.client.get(reverse("commerce:purchase_return_print", args=[pr.id])).status_code, (302, 404))
        self.assertIn(self.client.get(reverse("commerce:purchase_return_api_detail", args=[pr.id])).status_code, (302, 404))

        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("commerce:purchase_return_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("commerce:purchase_return_detail", args=[pr.id])).status_code, 200)
        pdf_resp = self.client.get(reverse("commerce:purchase_return_print", args=[pr.id]) + "?format=pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))
