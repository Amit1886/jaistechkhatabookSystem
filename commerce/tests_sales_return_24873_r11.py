from decimal import Decimal
import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from commerce.models import Invoice, Order, OrderItem, Product, SalesReturn, Warehouse
from commerce.services.sales_returns import (
    approve_sales_return,
    cancel_sales_return,
    create_sales_return,
    post_sales_return_ledger,
    post_sales_return_stock,
    submit_sales_return,
)
from khataapp.models import Party
from ledger.models import LedgerEntry, LedgerTransaction, StockLedger

User = get_user_model()


class SalesReturnR11Tests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="sr_owner", email="sr_owner@example.com", password="pw", is_superuser=True, is_staff=True)
        self.other_owner = User.objects.create_user(username="sr_other", email="sr_other@example.com", password="pw")
        self.party = Party.objects.create(owner=self.owner, name="SR Customer", mobile="7777770001")
        self.product = Product.objects.create(owner=self.owner, name="Widget SR", price=Decimal("100.00"), stock=10)
        self.warehouse = Warehouse.objects.create(name="Main WH")
        self.order = Order.objects.create(owner=self.owner, party=self.party, status="confirmed")
        OrderItem.objects.create(order=self.order, product=self.product, qty=5, price=Decimal("100.00"))
        self.invoice = Invoice.objects.create(order=self.order, number="INV-SR-001", amount=Decimal("500.00"))

    def test_partial_return_and_excess_qty_rejection(self):
        sr1 = create_sales_return(
            owner=self.owner,
            party=self.party,
            product=self.product,
            invoice=self.invoice,
            qty=Decimal("3.00"),
            amount=Decimal("300.00"),
            reason="Partial return",
        )
        self.assertEqual(sr1.status, "draft")

        with self.assertRaises(ValidationError):
            create_sales_return(
                owner=self.owner,
                party=self.party,
                product=self.product,
                invoice=self.invoice,
                qty=Decimal("3.00"),
                amount=Decimal("200.00"),
                reason="Excess qty",
            )

    def test_saleable_approval_posts_stock_and_ledger_and_reversal(self):
        sr = create_sales_return(
            owner=self.owner,
            party=self.party,
            product=self.product,
            invoice=self.invoice,
            qty=Decimal("2.00"),
            amount=Decimal("200.00"),
            reason="Unopened box",
        )
        submit_sales_return(sr, self.owner)
        sr, stock_entry, gl_txn = approve_sales_return(sr, self.owner, warehouse=self.warehouse, condition="saleable")
        self.assertEqual(sr.status, "approved")
        self.assertIsNotNone(stock_entry)
        self.assertEqual(stock_entry.movement, StockLedger.Movement.IN)
        self.assertEqual(stock_entry.quantity_in, Decimal("2.00"))
        self.assertEqual(stock_entry.warehouse_id, self.warehouse.id)
        self.assertEqual(gl_txn.total_debit, Decimal("200.00"))
        self.assertEqual(gl_txn.total_credit, Decimal("200.00"))

        # Idempotent re-post
        self.assertEqual(post_sales_return_stock(sr, warehouse=self.warehouse).id, stock_entry.id)
        self.assertEqual(post_sales_return_ledger(sr).id, gl_txn.id)

        # Product.stock was NOT mutated directly
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 10)

        # Cancel creates both StockLedger OUT reversal and LedgerTransaction reversal
        cancel_sales_return(sr, self.owner, reason="Cancelled")
        sr.refresh_from_db()
        self.assertEqual(sr.status, "cancelled")
        self.assertTrue(
            StockLedger.objects.filter(
                owner=self.owner,
                reference_type="SalesReturnReversal",
                reference_id=sr.id,
                movement=StockLedger.Movement.OUT,
                quantity_out=Decimal("2.00"),
            ).exists()
        )
        self.assertTrue(
            LedgerTransaction.objects.filter(
                owner=self.owner,
                reference_type="SalesReturnReversal",
                reference_id=sr.id,
            ).exists()
        )

    def test_damaged_return_does_not_restock_and_tenant_isolation_and_pdf(self):
        sr = create_sales_return(
            owner=self.owner,
            party=self.party,
            product=self.product,
            invoice=self.invoice,
            qty=Decimal("1.00"),
            amount=Decimal("100.00"),
            reason="Broken",
        )
        sr, stock_entry, gl_txn = approve_sales_return(sr, self.owner, warehouse=self.warehouse, condition="damaged")
        self.assertIsNone(stock_entry)
        self.assertEqual(StockLedger.objects.filter(reference_id=sr.id).count(), 0)
        self.assertEqual(gl_txn.total_debit, Decimal("100.00"))

        self.client.force_login(self.other_owner)
        self.assertIn(self.client.get(reverse("commerce:sales_return_detail", args=[sr.id])).status_code, (302, 404))
        self.assertIn(self.client.get(reverse("commerce:sales_return_print", args=[sr.id])).status_code, (302, 404))
        self.assertIn(self.client.get(reverse("commerce:sales_return_api_detail", args=[sr.id])).status_code, (302, 404))

        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("commerce:sales_return_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("commerce:sales_return_detail", args=[sr.id])).status_code, 200)
        pdf_resp = self.client.get(reverse("commerce:sales_return_print", args=[sr.id]) + "?format=pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))
