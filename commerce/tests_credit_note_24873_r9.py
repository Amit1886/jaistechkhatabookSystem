from decimal import Decimal
import json

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from commerce.models import CreditNote, Invoice, Order, Product
from commerce.services.credit_notes import (
    approve_credit_note,
    cancel_credit_note,
    create_credit_note,
    post_credit_note_to_ledger,
    reject_credit_note,
    submit_credit_note,
)
from khataapp.models import Party
from ledger.models import LedgerEntry, LedgerTransaction, StockLedger

User = get_user_model()


class CreditNoteR9Tests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="cn_owner", email="cn_owner@example.com", password="pw")
        self.other_owner = User.objects.create_user(username="cn_other", email="cn_other@example.com", password="pw")
        self.party = Party.objects.create(owner=self.owner, name="Acme Customer", mobile="9999990001")
        self.other_party = Party.objects.create(owner=self.other_owner, name="Other Customer", mobile="9999990002")
        self.product = Product.objects.create(owner=self.owner, name="Widget A", price=Decimal("100.00"), stock=10)
        self.order = Order.objects.create(owner=self.owner, party=self.party, status="confirmed")
        self.invoice = Invoice.objects.create(order=self.order, number="INV-CN-001", amount=Decimal("500.00"))

    def test_create_validate_and_prevent_excessive_or_cancelled_invoice_credit(self):
        cn = create_credit_note(
            owner=self.owner,
            party=self.party,
            invoice=self.invoice,
            amount=Decimal("200.00"),
            tax_amount=Decimal("36.00"),
            reason="Rate difference",
        )
        self.assertEqual(cn.status, "draft")
        self.assertTrue(cn.number.startswith("CN-"))

        with self.assertRaises(ValidationError):
            create_credit_note(
                owner=self.owner,
                party=self.party,
                invoice=self.invoice,
                amount=Decimal("300.00"),
                tax_amount=Decimal("0.00"),
                reason="Excessive",
            )

        cancelled_order = Order.objects.create(owner=self.owner, party=self.party, status="cancelled")
        cancelled_inv = Invoice.objects.create(order=cancelled_order, number="INV-CN-CANC", amount=Decimal("100.00"))
        with self.assertRaises(ValidationError):
            create_credit_note(
                owner=self.owner,
                party=self.party,
                invoice=cancelled_inv,
                amount=Decimal("50.00"),
            )

    def test_approval_posts_balanced_idempotent_ledger_without_stock_change(self):
        cn = create_credit_note(
            owner=self.owner,
            party=self.party,
            invoice=self.invoice,
            amount=Decimal("100.00"),
            tax_amount=Decimal("18.00"),
            reason="Discount adjustment",
        )
        submit_credit_note(cn, self.owner)
        cn, gl_txn = approve_credit_note(cn, self.owner)
        self.assertEqual(cn.status, "approved")
        self.assertEqual(gl_txn.total_debit, Decimal("118.00"))
        self.assertEqual(gl_txn.total_credit, Decimal("118.00"))
        self.assertEqual(gl_txn.entries.count(), 3)

        # Idempotent re-post returns same transaction
        gl_txn_2 = post_credit_note_to_ledger(cn)
        self.assertEqual(gl_txn.id, gl_txn_2.id)

        # Financial-only credit must NOT change product stock or create StockLedger rows
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 10)
        self.assertEqual(StockLedger.objects.count(), 0)

        # Cancel creates auditable reversal without deleting original entries
        cancel_credit_note(cn, self.owner, reason="Entered in error")
        cn.refresh_from_db()
        self.assertEqual(cn.status, "cancelled")
        rev = LedgerTransaction.objects.filter(
            owner=self.owner,
            reference_type="CreditNoteReversal",
            reference_id=cn.id,
        ).first()
        self.assertIsNotNone(rev)
        self.assertEqual(rev.total_debit, Decimal("118.00"))
        self.assertEqual(rev.total_credit, Decimal("118.00"))
        self.assertEqual(LedgerEntry.objects.filter(transaction=gl_txn).count(), 3)

    def test_tenant_isolation_views_api_and_pdf_print(self):
        cn = create_credit_note(
            owner=self.owner,
            party=self.party,
            invoice=self.invoice,
            amount=Decimal("150.00"),
            tax_amount=Decimal("0.00"),
            reason="Service credit",
        )
        # Other tenant gets 404 on detail, print, and API
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(reverse("commerce:credit_note_detail", args=[cn.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("commerce:credit_note_print", args=[cn.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("commerce:credit_note_api_detail", args=[cn.id])).status_code, 404)

        # Owner can view list, detail, HTML print, PDF print, and API
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("commerce:credit_note_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("commerce:credit_note_detail", args=[cn.id])).status_code, 200)
        html_resp = self.client.get(reverse("commerce:credit_note_print", args=[cn.id]) + "?paper=80mm")
        self.assertEqual(html_resp.status_code, 200)
        self.assertIn(b"CREDIT NOTE", html_resp.content)

        pdf_resp = self.client.get(reverse("commerce:credit_note_print", args=[cn.id]) + "?format=pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

        api_create = self.client.post(
            reverse("commerce:credit_note_api_list"),
            data=json.dumps({"party_id": self.party.id, "invoice_id": self.invoice.id, "amount": "50.00", "reason": "API"}),
            content_type="application/json",
        )
        self.assertEqual(api_create.status_code, 201)
