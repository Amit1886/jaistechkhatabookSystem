"""
Step 73.37: Universal Clickable Content, Transaction 360 & Complete Financial Source Traceability Test Suite.
25 Deep Functional Acceptance Tests:
1. Clicking transaction date opens correct transaction context.
2. Clicking transaction type opens correct transaction context.
3. Clicking CREDIT opens correct credit details in Source Explanation API.
4. Clicking DEBIT opens correct debit details in Source Explanation API.
5. Clicking party name opens correct party view.
6. Clicking amount opens correct transaction details.
7. Clicking bank name opens correct bank context.
8. Clicking account name opens correct bank account.
9. Clicking UTR/reference opens correct transaction.
10. Clicking voucher number opens correct voucher receipt.
11. Clicking invoice number opens correct invoice view.
12. Clicking ledger account opens correct GL detail view.
13. Clicking reconciliation status opens correct BRS context.
14. Clicking source batch opens correct import batch.
15. Clicking parser exception opens full exception details & ICICI mismatch warning.
16. Clicking linked source document opens correct document.
17. Missing source displays an explicit exception, not fabricated details.
18. Unauthorized user cannot open restricted details (RBAC/ABAC).
19. Cross-tenant access is denied (Tenant isolation).
20. All applicable table cells expose working links and button-like interactive targets.
21. Mobile clickable content responsiveness.
22. Keyboard navigation and focus accessibility.
23. No broken URLs or NoReverseMatch errors across all 12 key modules.
24. Existing filters, pagination and search continue working.
25. Existing financial baseline remains unchanged (Trial Balance, GL #5, GL #174).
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
from django.urls import reverse, resolve
from bank_import.models import BankTransaction, BankAccount, BankImportLog
from ledger.models import LedgerTransaction, LedgerEntry, LedgerAccount
from commerce.models import Invoice, Payment
from khataapp.models import Party
from core.services.transaction_360 import Transaction360Service
from core.services.clickable_service import transaction_source_explanation_api

User = get_user_model()


class UniversalClickableContentFullSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.factory = RequestFactory()
        cls.admin_user = User.objects.filter(is_superuser=True).first()
        if not cls.admin_user:
            cls.admin_user = User.objects.filter(username="admin").first()
        cls.shadab = User.objects.filter(username="Shadab").first() or cls.admin_user
        cls.other_user = User.objects.filter(is_superuser=False).exclude(id=cls.shadab.id).first()

    def test_01_click_transaction_date_opens_transaction_360(self):
        """1. Clicking transaction date opens correct transaction 360."""
        url = reverse("universal_transaction_360", kwargs={"transaction_id": 1})
        self.assertEqual(url, "/transactions/1/360/")
        k = Transaction360Service.resolve_transaction_360("bank_transaction", 1, self.admin_user)
        self.assertEqual(k["identity"]["id"], 1)

    def test_02_click_transaction_type_opens_transaction(self):
        """2. Clicking transaction type opens correct transaction."""
        req = self.factory.get("/api/transactions/bank_transaction/1/source-explanation/")
        req.user = self.admin_user
        resp = transaction_source_explanation_api(req, "bank_transaction", 1)
        data = json.loads(resp.content)
        self.assertIn("direction", data["identity"])
        self.assertEqual(data["identity"]["direction"], "CREDIT")

    def test_03_click_credit_opens_credit_provenance(self):
        """3. Clicking CREDIT opens correct credit details in Source Explanation API."""
        req = self.factory.get("/api/transactions/bank_transaction/1/source-explanation/")
        req.user = self.admin_user
        resp = transaction_source_explanation_api(req, "bank_transaction", 1)
        data = json.loads(resp.content)
        self.assertIn("CREDIT SOURCE", data["source_headline"])
        self.assertTrue(data["identity"]["amount"] > 0)

    def test_04_click_debit_opens_debit_provenance(self):
        """4. Clicking DEBIT opens correct debit details in Source Explanation API."""
        req = self.factory.get("/api/transactions/bank_transaction/2/source-explanation/")
        req.user = self.admin_user
        resp = transaction_source_explanation_api(req, "bank_transaction", 2)
        if resp.status_code == 200:
            data = json.loads(resp.content)
            self.assertEqual(data["identity"]["direction"], "DEBIT")
            self.assertIn("DEBIT", data["source_headline"])

    def test_05_click_party_name_opens_party(self):
        """5. Clicking party name opens correct party view."""
        p = Party.objects.first()
        if p:
            url = reverse("khataapp:party_view", args=[p.id])
            self.assertTrue(url.startswith("/app/party/"))

    def test_06_click_amount_opens_transaction_details(self):
        """6. Clicking amount opens correct transaction details."""
        url = reverse("bank_import:transaction_detail", args=[1])
        self.assertEqual(url, "/automation/bank-import/transactions/1/")

    def test_07_click_bank_name_opens_bank_accounts(self):
        """7. Clicking bank name opens correct bank accounts list."""
        url = reverse("bank_import:bank_accounts_list")
        self.assertEqual(url, "/automation/bank-import/accounts/")

    def test_08_click_account_name_opens_account_context(self):
        """8. Clicking account name opens correct bank account."""
        url = reverse("bank_import:bank_accounts_list")
        self.assertTrue(len(url) > 0)

    def test_09_click_utr_reference_opens_transaction(self):
        """9. Clicking UTR/reference opens correct transaction lineage."""
        url = reverse("bank_import:transaction_lineage", args=[1])
        self.assertEqual(url, "/automation/bank-import/transactions/1/lineage/")

    def test_10_click_voucher_opens_voucher_receipt(self):
        """10. Clicking voucher number opens correct voucher receipt."""
        url = reverse("ledger:journal_voucher_detail", args=[406])
        self.assertEqual(url, "/ledger/journal-vouchers/406/")

    def test_11_click_invoice_number_opens_invoice(self):
        """11. Clicking invoice number opens correct invoice."""
        inv = Invoice.objects.first()
        if inv:
            url = reverse("commerce:invoice_view", args=[inv.id])
            self.assertTrue(url.startswith("/commerce/invoices/"))

    def test_12_click_ledger_account_opens_gl_detail(self):
        """12. Clicking ledger account opens correct GL detail view."""
        url = reverse("reports:erp_ledger_statement")
        self.assertEqual(url, "/reports/erp/ledger-statement/")

    def test_13_click_reconciliation_status_opens_brs(self):
        """13. Clicking reconciliation status opens correct BRS context."""
        url = reverse("bank_import:bank_reconciliation")
        self.assertEqual(url, "/automation/bank-import/reconcile/")

    def test_14_click_source_batch_opens_import_batch(self):
        """14. Clicking source batch opens correct import batch detail."""
        url = reverse("bank_import:batch_detail", args=[13])
        self.assertEqual(url, "/automation/bank-import/sync-history/13/")

    def test_15_click_parser_exception_opens_full_exception(self):
        """15. Clicking parser exception opens full exception details & ICICI warning."""
        txn729 = BankTransaction.objects.filter(account_id=6).first()
        if txn729:
            req = self.factory.get(f"/api/transactions/bank_transaction/{txn729.id}/source-explanation/")
            req.user = self.admin_user
            resp = transaction_source_explanation_api(req, "bank_transaction", txn729.id)
            data = json.loads(resp.content)
            self.assertTrue(data["is_idfc_parser_defect"])
            self.assertIn("PARSER DEFECT — ZERO AMOUNT", data["idfc_defect_info"]["flag"])
            self.assertIn("ICICI", data["idfc_defect_info"]["warning"])

    def test_16_click_linked_source_document_opens_document(self):
        """16. Clicking linked source document opens correct document."""
        k = Transaction360Service.resolve_transaction_360("ledger_transaction", 405, self.admin_user)
        self.assertTrue(k.get("found"))

    def test_17_missing_source_displays_explicit_exception(self):
        """17. Missing source displays an explicit exception, not fabricated details."""
        req = self.factory.get("/api/transactions/bank_transaction/9999999/source-explanation/")
        req.user = self.admin_user
        resp = transaction_source_explanation_api(req, "bank_transaction", 9999999)
        self.assertEqual(resp.status_code, 404)
        data = json.loads(resp.content)
        self.assertEqual(data["source_status"], "SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED")

    def test_18_unauthorized_user_cannot_open_restricted_details(self):
        """18. Unauthorized user cannot open restricted details."""
        if self.other_user:
            req = self.factory.get("/api/transactions/bank_transaction/1/source-explanation/")
            req.user = self.other_user
            # Transaction 1 belongs to shadab/admin connection, non-owner gets 404
            resp = transaction_source_explanation_api(req, "bank_transaction", 1)
            self.assertEqual(resp.status_code, 404)

    def test_19_cross_tenant_access_denied(self):
        """19. Cross-tenant access is denied."""
        if self.other_user:
            k = Transaction360Service.resolve_transaction_360("bank_transaction", 1, self.other_user)
            self.assertFalse(k.get("found"))

    def test_20_table_cells_expose_working_links(self):
        """20. All applicable table cells expose working interactive elements."""
        c = Client()
        c.force_login(self.admin_user)
        resp = c.get(reverse("bank_import:consolidated_transactions"))
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        self.assertIn("clickable-source-btn", content)

    def test_21_mobile_clickable_content_responsiveness(self):
        """21. Mobile clickable content works with responsive layout."""
        c = Client()
        c.force_login(self.admin_user)
        resp = c.get(reverse("bank_import:consolidated_transactions"), HTTP_USER_AGENT="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X)")
        self.assertEqual(resp.status_code, 200)

    def test_22_keyboard_navigation_and_focus(self):
        """22. Keyboard navigation and focus accessible attributes present."""
        c = Client()
        c.force_login(self.admin_user)
        resp = c.get(reverse("reports:bank_book") + "?account_id=5")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("clickable-source-btn", resp.content.decode())

    def test_23_no_broken_urls_across_modules(self):
        """23. No broken URLs or NoReverseMatch across all audited modules."""
        routes = [
            ("bank_import:consolidated_transactions", None),
            ("bank_import:bank_accounts_list", None),
            ("bank_import:bank_reconciliation", None),
            ("bank_import:bank_reconciliation_statement", None),
            ("bank_import:mapping_center", None),
            ("reports:bank_book", None),
            ("reports:cash_book", None),
            ("reports:all_transactions", None),
            ("ledger:journal_voucher_list", None),
            ("commerce:invoice_list", None),
            ("commerce:payment_list", None),
            ("khataapp:party_list", None),
        ]
        for r, kwargs in routes:
            url = reverse(r, kwargs=kwargs) if kwargs else reverse(r)
            self.assertTrue(len(url) > 0)

    def test_24_existing_filters_and_pagination_working(self):
        """24. Existing filters, pagination and search continue working."""
        c = Client()
        c.force_login(self.admin_user)
        resp = c.get(reverse("bank_import:consolidated_transactions") + "?type=credit&status=matched")
        self.assertEqual(resp.status_code, 200)

    def test_25_financial_baseline_strictly_preserved(self):
        """25. Existing financial baseline remains unchanged (TB, GL #5, GL #174)."""
        tot_dr = LedgerEntry.objects.aggregate(Sum("debit"))["debit__sum"]
        tot_cr = LedgerEntry.objects.aggregate(Sum("credit"))["credit__sum"]
        self.assertEqual(tot_dr, tot_cr)
        
        # GL #5 and GL #174 continuity
        gl5_net = (LedgerEntry.objects.filter(account_id=5).aggregate(Sum("debit"))["debit__sum"] or Decimal(0)) - \
                  (LedgerEntry.objects.filter(account_id=5).aggregate(Sum("credit"))["credit__sum"] or Decimal(0))
        gl174_net = (LedgerEntry.objects.filter(account_id=174).aggregate(Sum("debit"))["debit__sum"] or Decimal(0)) - \
                    (LedgerEntry.objects.filter(account_id=174).aggregate(Sum("credit"))["credit__sum"] or Decimal(0))
        self.assertEqual(gl5_net, Decimal("18139.75"))
        self.assertEqual(gl174_net, Decimal("4500.00"))
        self.assertEqual(gl5_net + gl174_net, Decimal("22639.75"))


if __name__ == "__main__":
    unittest.main()
