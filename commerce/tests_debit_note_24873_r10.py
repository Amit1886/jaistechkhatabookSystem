from decimal import Decimal
import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from commerce.models import DebitNote, Order, Product
from commerce.services.debit_notes import (
    approve_debit_note,
    cancel_debit_note,
    create_debit_note,
    post_debit_note_to_ledger,
    submit_debit_note,
)
from khataapp.models import Party
from ledger.models import LedgerEntry, LedgerTransaction, StockLedger

User = get_user_model()


class DebitNoteR10Tests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="dn_owner", email="dn_owner@example.com", password="pw")
        self.other_owner = User.objects.create_user(username="dn_other", email="dn_other@example.com", password="pw")
        self.supplier = Party.objects.create(owner=self.owner, name="Acme Supplier", mobile="8888880001")
        self.product = Product.objects.create(owner=self.owner, name="Raw Material A", price=Decimal("100.00"), stock=20)
        self.order = Order.objects.create(owner=self.owner, party=self.supplier, status="confirmed")

    def test_create_validate_and_prevent_cancelled_order_debit(self):
        dn = create_debit_note(
            owner=self.owner,
            party=self.supplier,
            order=self.order,
            amount=Decimal("250.00"),
            tax_amount=Decimal("45.00"),
            reason="Supplier overcharge",
        )
        self.assertEqual(dn.status, "draft")
        self.assertTrue(dn.number.startswith("DN-"))

        cancelled_order = Order.objects.create(owner=self.owner, party=self.supplier, status="cancelled")
        with self.assertRaises(ValidationError):
            create_debit_note(
                owner=self.owner,
                party=self.supplier,
                order=cancelled_order,
                amount=Decimal("50.00"),
            )

    def test_approval_posts_balanced_supplier_debit_ledger_without_stock_change(self):
        dn = create_debit_note(
            owner=self.owner,
            party=self.supplier,
            order=self.order,
            amount=Decimal("100.00"),
            tax_amount=Decimal("18.00"),
            reason="Short supply claim",
        )
        submit_debit_note(dn, self.owner)
        dn, gl_txn = approve_debit_note(dn, self.owner)
        self.assertEqual(dn.status, "approved")
        self.assertEqual(gl_txn.voucher_type, LedgerTransaction.VoucherType.DEBIT_NOTE)
        self.assertEqual(gl_txn.total_debit, Decimal("118.00"))
        self.assertEqual(gl_txn.total_credit, Decimal("118.00"))
        self.assertEqual(gl_txn.entries.count(), 3)

        # Idempotent re-post
        gl_txn_2 = post_debit_note_to_ledger(dn)
        self.assertEqual(gl_txn.id, gl_txn_2.id)

        # Financial-only adjustment must NOT change product stock or create StockLedger rows
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 20)
        self.assertEqual(StockLedger.objects.count(), 0)

        # Cancel creates auditable reversal without deleting original entries
        cancel_debit_note(dn, self.owner, reason="Settled separately")
        dn.refresh_from_db()
        self.assertEqual(dn.status, "cancelled")
        rev = LedgerTransaction.objects.filter(
            owner=self.owner,
            reference_type="DebitNoteReversal",
            reference_id=dn.id,
        ).first()
        self.assertIsNotNone(rev)
        self.assertEqual(rev.total_debit, Decimal("118.00"))
        self.assertEqual(rev.total_credit, Decimal("118.00"))
        self.assertEqual(LedgerEntry.objects.filter(transaction=gl_txn).count(), 3)

    def test_tenant_isolation_views_api_and_pdf_print(self):
        dn = create_debit_note(
            owner=self.owner,
            party=self.supplier,
            order=self.order,
            amount=Decimal("150.00"),
            tax_amount=Decimal("0.00"),
            reason="Freight claim",
        )
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(reverse("commerce:debit_note_detail", args=[dn.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("commerce:debit_note_print", args=[dn.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("commerce:debit_note_api_detail", args=[dn.id])).status_code, 404)

        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("commerce:debit_note_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("commerce:debit_note_detail", args=[dn.id])).status_code, 200)
        html_resp = self.client.get(reverse("commerce:debit_note_print", args=[dn.id]) + "?paper=80mm")
        self.assertEqual(html_resp.status_code, 200)
        self.assertIn(b"DEBIT NOTE", html_resp.content)

        pdf_resp = self.client.get(reverse("commerce:debit_note_print", args=[dn.id]) + "?format=pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

        api_create = self.client.post(
            reverse("commerce:debit_note_api_list"),
            data=json.dumps({"party_id": self.supplier.id, "order_id": self.order.id, "amount": "50.00", "reason": "API"}),
            content_type="application/json",
        )
        self.assertEqual(api_create.status_code, 201)
