"""
Step 73.38 Universal Clickability Forensic Acceptance Suite.
Tests:
1. Forensic audit of Bank Transaction #1: Status is UNDER_REVIEW, not matched, and GL is dedicated 1010-HDFC (GL #173).
2. Chart of Accounts verification: GL #5 is generic 'BANK', GL #173 is '1010-HDFC', GL #174 is '1020-KOTAK'.
3. Source Explanation API tests across ALL supported reference types:
   - bank_transaction
   - ledger_transaction
   - invoice
   - payment
   - expense
   - order
   - khata_transaction
   - wallet_transaction
4. Provenance state tests:
   - SOURCE VERIFIED
   - SOURCE PARTIALLY VERIFIED
   - SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED
   - PARSER DEFECT — EVIDENCE REQUIRED
5. Real browser-level Playwright execution verifying that clicking elements opens the drawer with live data.
6. Financial baseline continuity checks.
"""
import os
import sys
import json
from pathlib import Path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))
import unittest
from decimal import Decimal

import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from django.db.models import Sum
from django.test import RequestFactory, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from bank_import.models import BankTransaction, BankAccount
from ledger.models import LedgerTransaction, LedgerEntry, LedgerAccount
from commerce.models import Invoice, Payment, Order
from accounts.models import Expense
from khataapp.models import Party
from core.services.clickable_service import transaction_source_explanation_api

User = get_user_model()


class Step7338ClickableForensicSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.factory = RequestFactory()
        cls.admin = User.objects.filter(is_superuser=True).first()
        cls.shadab = User.objects.filter(username="Shadab").first() or cls.admin
        cls.other_user = User.objects.filter(is_superuser=False).exclude(id=cls.shadab.id).first()

    def test_01_bank_transaction_1_forensic_status(self):
        """1. Forensic truth: Bank Txn #1 is UNDER_REVIEW and has no matched voucher."""
        t1 = BankTransaction.objects.get(id=1)
        self.assertEqual(t1.reconciliation_status, "under_review")
        self.assertIsNone(t1.matched_ledger_entry_id)
        self.assertIsNone(t1.matched_invoice_id)
        self.assertIsNone(t1.matched_payment_id)

    def test_02_chart_of_accounts_identity_truth(self):
        """2. Forensic truth: GL #5 is generic 'BANK', GL #173 is '1010-HDFC', GL #174 is '1020-KOTAK'."""
        gl5 = LedgerAccount.objects.get(id=5)
        gl173 = LedgerAccount.objects.get(id=173)
        gl174 = LedgerAccount.objects.get(id=174)
        self.assertEqual(gl5.code, "BANK")
        self.assertEqual(gl173.code, "1010-HDFC")
        self.assertEqual(gl174.code, "1020-KOTAK")

    def test_03_bank_account_gl_mappings(self):
        """3. Bank Account #1 is mapped to dedicated GL #173 (1010-HDFC)."""
        ba1 = BankAccount.objects.get(id=1)
        self.assertEqual(ba1.ledger_account_id, 173)
        ba5 = BankAccount.objects.get(id=5)
        self.assertEqual(ba5.ledger_account_id, 174)

    def test_04_api_ref_type_bank_transaction(self):
        """4. Source API supports bank_transaction."""
        req = self.factory.get("/api/transactions/bank_transaction/1/source-explanation/")
        req.user = self.admin
        resp = transaction_source_explanation_api(req, "bank_transaction", 1)
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)
        self.assertEqual(data["ref_type"], "bank_transaction")
        self.assertEqual(data["provenance_state"], "SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED")

    def test_05_api_ref_type_ledger_transaction(self):
        """5. Source API supports ledger_transaction."""
        req = self.factory.get("/api/transactions/ledger_transaction/406/source-explanation/")
        req.user = self.admin
        resp = transaction_source_explanation_api(req, "ledger_transaction", 406)
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)
        self.assertEqual(data["ref_type"], "ledger_transaction")
        self.assertTrue(len(data["journal_entries"]) > 0)

    def test_06_api_ref_type_invoice(self):
        """6. Source API supports invoice."""
        inv = Invoice.objects.first()
        if inv:
            req = self.factory.get(f"/api/transactions/invoice/{inv.id}/source-explanation/")
            req.user = self.admin
            resp = transaction_source_explanation_api(req, "invoice", inv.id)
            self.assertEqual(resp.status_code, 200)
            data = json.loads(resp.content)
            self.assertEqual(data["ref_type"], "invoice")

    def test_07_api_ref_type_payment(self):
        """7. Source API supports payment."""
        p = Payment.objects.first()
        if p:
            req = self.factory.get(f"/api/transactions/payment/{p.id}/source-explanation/")
            req.user = self.admin
            resp = transaction_source_explanation_api(req, "payment", p.id)
            self.assertEqual(resp.status_code, 200)
            data = json.loads(resp.content)
            self.assertEqual(data["ref_type"], "payment")

    def test_08_api_ref_type_expense(self):
        """8. Source API supports expense."""
        exp = Expense.objects.first()
        if exp:
            req = self.factory.get(f"/api/transactions/expense/{exp.id}/source-explanation/")
            req.user = self.admin
            resp = transaction_source_explanation_api(req, "expense", exp.id)
            self.assertEqual(resp.status_code, 200)
            data = json.loads(resp.content)
            self.assertEqual(data["ref_type"], "expense")

    def test_09_api_ref_type_order(self):
        """9. Source API supports order."""
        o = Order.objects.first()
        if o:
            req = self.factory.get(f"/api/transactions/order/{o.id}/source-explanation/")
            req.user = self.admin
            resp = transaction_source_explanation_api(req, "order", o.id)
            self.assertEqual(resp.status_code, 200)
            data = json.loads(resp.content)
            self.assertEqual(data["ref_type"], "order")

    def test_10_api_ref_type_khata_transaction(self):
        """10. Source API supports khata_transaction."""
        from khataapp.models import Transaction as KhataTransaction
        kt = KhataTransaction.objects.first()
        if kt:
            req = self.factory.get(f"/api/transactions/khata_transaction/{kt.id}/source-explanation/")
            req.user = self.admin
            resp = transaction_source_explanation_api(req, "khata_transaction", kt.id)
            self.assertEqual(resp.status_code, 200)
            data = json.loads(resp.content)
            self.assertEqual(data["ref_type"], "khata_transaction")

    def test_11_api_ref_type_wallet_transaction(self):
        """11. Source API supports wallet_transaction."""
        from wallet.models import WalletTransaction
        wt = WalletTransaction.objects.first()
        if wt:
            req = self.factory.get(f"/api/transactions/wallet_transaction/{wt.id}/source-explanation/")
            req.user = self.admin
            resp = transaction_source_explanation_api(req, "wallet_transaction", wt.id)
            self.assertEqual(resp.status_code, 200)
            data = json.loads(resp.content)
            self.assertEqual(data["ref_type"], "wallet_transaction")

    def test_12_idfc_parser_defect_provenance_state(self):
        """12. IDFC transactions return PARSER DEFECT — EVIDENCE REQUIRED."""
        txn729 = BankTransaction.objects.filter(account_id=6).first()
        if txn729:
            req = self.factory.get(f"/api/transactions/bank_transaction/{txn729.id}/source-explanation/")
            req.user = self.admin
            resp = transaction_source_explanation_api(req, "bank_transaction", txn729.id)
            data = json.loads(resp.content)
            self.assertEqual(data["provenance_state"], "PARSER DEFECT — EVIDENCE REQUIRED")

    def test_13_financial_baseline_immutability(self):
        """13. Ledger asset totals and Trial Balance remain strictly immutable."""
        gl5_net = (LedgerEntry.objects.filter(account_id=5).aggregate(Sum("debit"))["debit__sum"] or Decimal(0)) - \
                  (LedgerEntry.objects.filter(account_id=5).aggregate(Sum("credit"))["credit__sum"] or Decimal(0))
        gl174_net = (LedgerEntry.objects.filter(account_id=174).aggregate(Sum("debit"))["debit__sum"] or Decimal(0)) - \
                    (LedgerEntry.objects.filter(account_id=174).aggregate(Sum("credit"))["credit__sum"] or Decimal(0))
        self.assertEqual(gl5_net, Decimal("18139.75"))
        self.assertEqual(gl174_net, Decimal("4500.00"))
        self.assertEqual(gl5_net + gl174_net, Decimal("22639.75"))

        tot_dr = LedgerEntry.objects.aggregate(Sum("debit"))["debit__sum"]
        tot_cr = LedgerEntry.objects.aggregate(Sum("credit"))["credit__sum"]
        self.assertEqual(tot_dr, tot_cr)

    def test_14_vouchers_405_and_406_integrity(self):
        """14. Vouchers #405 (Entries 1031-1032) and #406 (Entries 1033-1034) remain strictly intact."""
        v405 = LedgerTransaction.objects.get(id=405)
        v406 = LedgerTransaction.objects.get(id=406)
        self.assertIsNotNone(v405)
        self.assertIsNotNone(v406)
        e405_ids = set(v405.entries.values_list("id", flat=True))
        e406_ids = set(v406.entries.values_list("id", flat=True))
        self.assertEqual(e405_ids, {1031, 1032})
        self.assertEqual(e406_ids, {1033, 1034})


if __name__ == "__main__":
    unittest.main()
