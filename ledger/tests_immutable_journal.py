from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from commerce.models import Product
from ledger.models import (
    ImmutableJournalPosting,
    JournalReversal,
    LedgerAccount,
    LedgerEntry,
    LedgerTransaction,
    StockLedger,
)
from ledger.services.posting import (
    GLLine,
    ImmutablePostingError,
    post_immutable_gl_transaction,
    reverse_immutable_gl_transaction,
    void_stock_ledger,
)


class ImmutableJournalFoundationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            username="batcha-owner",
            email="batcha-user-owner@example.test",
            password="test-password",
        )
        self.other_owner = User.objects.create_user(
            username="batcha-other",
            email="batcha-user-other@example.test",
            password="test-password",
        )
        self.cash = LedgerAccount.objects.create(owner=self.owner, code="CASH-IMM", name="Cash", account_type="asset")
        self.sales = LedgerAccount.objects.create(owner=self.owner, code="SALES-IMM", name="Sales", account_type="income")

    def _lines(self, amount="100.00"):
        value = Decimal(amount)
        return [
            GLLine(account=self.cash, debit=value, description="Cash received"),
            GLLine(account=self.sales, credit=value, description="Sales income"),
        ]

    def _post(self):
        return post_immutable_gl_transaction(
            owner=self.owner,
            voucher_type=LedgerTransaction.VoucherType.JOURNAL,
            reference_type="tests.ImmutableSource",
            reference_id=101,
            date="2026-12-10",
            reference_no="IMM-101",
            narration="isolated test journal",
            lines=self._lines(),
            posted_by=self.owner,
        )

    def test_posting_is_balanced_and_exact_retry_is_idempotent(self):
        first = self._post()
        second = self._post()
        self.assertEqual(first.id, second.id)
        self.assertEqual(first.total_debit, Decimal("100.00"))
        self.assertEqual(first.total_credit, Decimal("100.00"))
        self.assertEqual(first.entries.count(), 2)
        self.assertTrue(ImmutableJournalPosting.objects.filter(transaction=first, owner=self.owner).exists())
        self.assertEqual(LedgerTransaction.objects.filter(owner=self.owner).count(), 1)

    def test_unbalanced_journal_is_rejected_without_writes(self):
        with self.assertRaises(ValueError):
            post_immutable_gl_transaction(
                owner=self.owner,
                voucher_type=LedgerTransaction.VoucherType.JOURNAL,
                reference_type="tests.Unbalanced",
                reference_id=102,
                date="2026-12-10",
                lines=[GLLine(account=self.cash, debit=Decimal("10.00"))],
            )
        self.assertFalse(LedgerTransaction.objects.filter(reference_type="tests.Unbalanced").exists())

    def test_mismatched_duplicate_is_rejected(self):
        self._post()
        with self.assertRaises(ImmutablePostingError):
            post_immutable_gl_transaction(
                owner=self.owner,
                voucher_type=LedgerTransaction.VoucherType.JOURNAL,
                reference_type="tests.ImmutableSource",
                reference_id=101,
                date="2026-12-10",
                reference_no="IMM-101",
                narration="changed amount",
                lines=self._lines("101.00"),
            )

    def test_original_is_preserved_and_reversal_is_single_inverse_journal(self):
        original = self._post()
        reversal = reverse_immutable_gl_transaction(
            owner=self.owner, transaction_id=original.id, reason="test correction", created_by=self.owner
        )
        retry = reverse_immutable_gl_transaction(
            owner=self.owner, transaction_id=original.id, reason="ignored retry", created_by=self.owner
        )
        self.assertEqual(reversal.id, retry.id)
        self.assertTrue(LedgerTransaction.objects.filter(id=original.id).exists())
        self.assertEqual(reversal.total_debit, original.total_credit)
        self.assertEqual(reversal.total_credit, original.total_debit)
        link = JournalReversal.objects.get(original_transaction=original)
        self.assertEqual(link.reversal_transaction_id, reversal.id)
        self.assertEqual(reversal.entries.first().debit, Decimal("0.00"))
        self.assertEqual(reversal.entries.first().credit, Decimal("100.00"))

    def test_immutable_header_and_entry_mutation_are_rejected(self):
        txn = self._post()
        txn.narration = "tamper"
        with self.assertRaises(ValidationError):
            txn.save()
        entry = txn.entries.first()
        entry.description = "tamper"
        with self.assertRaises(ValidationError):
            entry.save()

    def test_cross_tenant_reversal_and_stock_evidence_deletion_are_rejected(self):
        txn = self._post()
        with self.assertRaises(ImmutablePostingError):
            reverse_immutable_gl_transaction(owner=self.other_owner, transaction_id=txn.id, reason="not permitted")
        with self.assertRaises(ImmutablePostingError):
            void_stock_ledger(owner=self.owner, reference_type="tests.ImmutableSource", reference_id=101)

    def test_posted_journal_and_entry_cannot_be_deleted(self):
        txn = self._post()
        entry = txn.entries.first()

        with self.assertRaises(ValidationError):
            entry.delete()
        with self.assertRaises(ValidationError):
            txn.delete()

        self.assertTrue(LedgerTransaction.objects.filter(id=txn.id).exists())
        self.assertTrue(LedgerEntry.objects.filter(id=entry.id).exists())

    def test_cross_tenant_posting_is_rejected_without_writes(self):
        other_cash = LedgerAccount.objects.create(
            owner=self.other_owner,
            code="CASH-OTHER",
            name="Other cash",
            account_type="asset",
        )

        with self.assertRaises(ImmutablePostingError):
            post_immutable_gl_transaction(
                owner=self.owner,
                voucher_type=LedgerTransaction.VoucherType.JOURNAL,
                reference_type="tests.CrossTenant",
                reference_id=103,
                date="2026-12-10",
                lines=[
                    GLLine(account=other_cash, debit=Decimal("50.00")),
                    GLLine(account=self.sales, credit=Decimal("50.00")),
                ],
            )

        self.assertFalse(LedgerTransaction.objects.filter(reference_type="tests.CrossTenant").exists())

    def test_existing_stock_evidence_is_preserved_when_void_is_attempted(self):
        product = Product.objects.create(
            name="Immutable stock test",
            price=Decimal("10.00"),
            sku="BATCHA-STOCK-001",
            owner=self.owner,
        )
        StockLedger.objects.create(
            owner=self.owner,
            product=product,
            movement=StockLedger.Movement.OUT,
            quantity_out=Decimal("3.00"),
            reference_type="tests.ImmutableSource",
            reference_id=101,
            reference_line_id=1,
        )
        txn = self._post()

        with self.assertRaises(ImmutablePostingError):
            void_stock_ledger(owner=self.owner, reference_type="tests.ImmutableSource", reference_id=101)

        self.assertTrue(
            StockLedger.objects.filter(
                owner=self.owner,
                reference_type="tests.ImmutableSource",
                reference_id=101,
            ).exists()
        )
        self.assertTrue(LedgerTransaction.objects.filter(id=txn.id).exists())

    def test_failed_posting_rolls_back_all_journal_writes(self):
        with patch("ledger.services.posting.LedgerEntry.objects.bulk_create", side_effect=RuntimeError("forced failure")):
            with self.assertRaises(RuntimeError):
                post_immutable_gl_transaction(
                    owner=self.owner,
                    voucher_type=LedgerTransaction.VoucherType.JOURNAL,
                    reference_type="tests.AtomicPosting",
                    reference_id=104,
                    date="2026-12-10",
                    lines=self._lines(),
                )

        self.assertFalse(LedgerTransaction.objects.filter(reference_type="tests.AtomicPosting").exists())
        self.assertFalse(ImmutableJournalPosting.objects.filter(source_type="tests.AtomicPosting").exists())

    def test_failed_reversal_rolls_back_reversal_link(self):
        original = self._post()

        with patch(
            "ledger.services.posting.post_immutable_gl_transaction",
            side_effect=RuntimeError("forced reversal failure"),
        ):
            with self.assertRaises(RuntimeError):
                reverse_immutable_gl_transaction(
                    owner=self.owner,
                    transaction_id=original.id,
                    reason="forced rollback",
                    created_by=self.owner,
                )

        self.assertFalse(JournalReversal.objects.filter(original_transaction=original).exists())
        self.assertTrue(LedgerTransaction.objects.filter(id=original.id).exists())
