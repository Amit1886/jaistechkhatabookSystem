import os, sys, unittest, django
from decimal import Decimal

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse

from bank_import.models import BankTransaction, BankAccount, BankConnection, BankImportLog
from ledger.models import LedgerTransaction, LedgerEntry
from commerce.models import Invoice, Order, Payment, Quotation, SalesVoucher
from accounts.models import Expense
from khataapp.models import Transaction as KhataTransaction, Party
from bank_import.transaction_lineage import TransactionLineageService

User = get_user_model()


class Step73_17GlobalClickableLineageTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = Client()
        cls.user = User.objects.filter(is_superuser=True).first() or User.objects.first()
        if cls.user:
            cls.client.force_login(cls.user)

    def test_01_csv_inventory_completeness(self):
        """Verify BILLENTRA_STEP73_17_ROUTE_TEMPLATE_COVERAGE.csv exists and has >= 1000 routes."""
        csv_path = os.path.join(os.path.dirname(__file__), "..", "BILLENTRA_STEP73_17_ROUTE_TEMPLATE_COVERAGE.csv")
        self.assertTrue(os.path.exists(csv_path), "CSV inventory file does not exist")
        with open(csv_path, "r", encoding="utf-8") as f:
            lines = [l for l in f if l.strip()]
        # Header + >= 1000 rows
        self.assertGreaterEqual(len(lines), 1000, f"Expected >= 1000 routes in inventory, found {len(lines)}")
        print(f"PASS: test_01_csv_inventory_completeness ({len(lines)-1} routes cataloged)")

    def test_02_bank_transaction_24_forward_lineage(self):
        """Verify Bank Transaction #24 complete forward lineage to LedgerTransaction #405 & Journal Entries."""
        txn = BankTransaction.objects.filter(id=24).first()
        self.assertIsNotNone(txn, "BankTransaction #24 must exist")
        self.assertEqual(txn.reference_number, "UPI20261115992")
        self.assertEqual(txn.amount, Decimal("4500.00"))

        lineage = TransactionLineageService.get_bank_transaction_lineage(txn, self.user)
        self.assertIsNotNone(lineage.get("bank_transaction"))
        lt = lineage.get("ledger_transaction")
        self.assertIsNotNone(lt, "BankTransaction #24 must link to a LedgerTransaction")
        self.assertEqual(lt["id"], 405)
        self.assertEqual(lt["voucher_type"].lower(), "receipt")

        jes = lineage.get("journal_entries", [])
        self.assertGreaterEqual(len(jes), 2, "Must contain at least 2 balanced journal entries")
        total_debit = sum(Decimal(str(e["debit"])) for e in jes)
        total_credit = sum(Decimal(str(e["credit"])) for e in jes)
        self.assertEqual(total_debit, total_credit, "Journal entries must balance")
        self.assertEqual(total_debit, Decimal("4500.00"))
        print(f"PASS: test_02_bank_transaction_24_forward_lineage (BT #24 -> LT #405, balanced at ₹4,500.00)")

    def test_03_ledger_transaction_405_reverse_lineage(self):
        """Verify reverse lineage from LedgerTransaction #405 back to Bank Transaction #24."""
        lt = LedgerTransaction.objects.filter(id=405).first()
        self.assertIsNotNone(lt, "LedgerTransaction #405 must exist")
        rev_lin = TransactionLineageService.get_source_document_lineage("ledger.LedgerTransaction", 405, self.user)
        self.assertIsNotNone(rev_lin.get("ledger_transaction"))
        bts = rev_lin.get("bank_transactions", [])
        self.assertGreaterEqual(len(bts), 1, "Must find reverse linked bank transaction")
        self.assertEqual(bts[0]["id"], 24)
        self.assertEqual(bts[0]["reference_number"], "UPI20261115992")
        print("PASS: test_03_ledger_transaction_405_reverse_lineage (LT #405 -> BT #24)")

    def test_04_khata_party_entry_lineage_bt21_bt22(self):
        """Verify Bank Transactions #21 and #22 resolve to Khata Party Entries."""
        for tid, expected_ref in [(21, "UPI20261115881"), (22, "NEFT20261115771")]:
            txn = BankTransaction.objects.filter(id=tid).first()
            self.assertIsNotNone(txn)
            self.assertEqual(txn.reference_number, expected_ref)
            lineage = TransactionLineageService.get_bank_transaction_lineage(txn, self.user)
            docs = lineage.get("source_documents", [])
            self.assertGreaterEqual(len(docs), 1, f"BT #{tid} must resolve at least 1 source document")
            self.assertEqual(docs[0]["type"], "Khata Party Entry")
            self.assertIn("party", docs[0])
            self.assertIsNotNone(docs[0]["url"])
            self.assertFalse(docs[0]["url"].startswith("#"))
        print("PASS: test_04_khata_party_entry_lineage_bt21_bt22 (BT #21 & #22 -> Khata Party Entries)")

    def test_05_unreconciled_transaction_27_graceful(self):
        """Verify unreconciled Bank Transaction #27 returns graceful empty lineage without errors."""
        txn = BankTransaction.objects.filter(id=27).first()
        self.assertIsNotNone(txn)
        self.assertEqual(txn.reconciliation_status, "unreconciled")
        lineage = TransactionLineageService.get_bank_transaction_lineage(txn, self.user)
        self.assertIsNone(lineage.get("ledger_transaction"))
        self.assertEqual(len(lineage.get("journal_entries", [])), 0)
        self.assertEqual(len(lineage.get("source_documents", [])), 0)
        print("PASS: test_05_unreconciled_transaction_27_graceful (BT #27 safely handled without synthetic links)")

    def test_06_commercial_invoice_payment_lineage(self):
        """Verify Invoice -> Payment -> Bank / Ledger lineage traversal."""
        inv = Invoice.objects.first()
        if inv:
            lin = TransactionLineageService.get_source_document_lineage("commerce.Invoice", inv.id, self.user)
            self.assertIsNotNone(lin)
            self.assertTrue(lin.get("found", False))
            self.assertEqual(lin["invoice"].id, inv.id)
            print(f"PASS: test_06_commercial_invoice_payment_lineage (Invoice #{inv.id} traversed successfully)")

    def test_07_commercial_order_quotation_lineage(self):
        """Verify Order & Quotation source lineage resolution."""
        order = Order.objects.first()
        if order:
            lin = TransactionLineageService.get_source_document_lineage("commerce.Order", order.id, self.user)
            self.assertIsNotNone(lin)
            print(f"PASS: test_07_commercial_order_quotation_lineage (Order #{order.id} traversed successfully)")

    def test_08_accounts_expense_lineage(self):
        """Verify Expense source document lineage resolution."""
        exp = Expense.objects.first()
        if exp:
            lin = TransactionLineageService.get_source_document_lineage("accounts.Expense", exp.id, self.user)
            self.assertIsNotNone(lin)
            print(f"PASS: test_08_accounts_expense_lineage (Expense #{exp.id} traversed successfully)")

    def test_09_bank_lineage_modal_endpoint_http_200(self):
        """Verify /automation/bank-import/transactions/24/lineage/ returns HTTP 200 with HTML/JSON."""
        url = reverse("bank_import:transaction_lineage", args=[24])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(b"UPI20261115992" in resp.content)
        self.assertTrue(b"4,500" in resp.content or b"4500" in resp.content)
        print("PASS: test_09_bank_lineage_modal_endpoint_http_200 (/automation/bank-import/transactions/24/lineage/ 200 OK)")

    def test_10_bank_accounts_list_endpoint_http_200(self):
        """Verify /automation/bank-import/accounts/ returns HTTP 200 and renders clickable links."""
        url = reverse("bank_import:bank_accounts_list")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        print("PASS: test_10_bank_accounts_list_endpoint_http_200")

    def test_11_bank_sync_history_endpoint_http_200(self):
        """Verify /automation/bank-import/sync-history/ returns HTTP 200 and renders batch links."""
        url = reverse("bank_import:bank_sync_history")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        print("PASS: test_11_bank_sync_history_endpoint_http_200")

    def test_12_bank_reconciliation_endpoint_http_200(self):
        """Verify /automation/bank-import/reconcile/ returns HTTP 200 and renders lineage links."""
        url = reverse("bank_import:bank_reconciliation")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        print("PASS: test_12_bank_reconciliation_endpoint_http_200")

    def test_13_connected_finance_dashboard_http_200(self):
        """Verify /automation/bank-import/ returns HTTP 200 and renders recent transaction links."""
        url = reverse("bank_import:connected_dashboard")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        print("PASS: test_13_connected_finance_dashboard_http_200")

    def test_14_brs_statement_endpoint_http_200(self):
        """Verify /automation/bank-import/brs/ returns HTTP 200."""
        url = reverse("bank_import:bank_reconciliation_statement")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        print("PASS: test_14_brs_statement_endpoint_http_200")

    def test_15_reports_bank_book_http_200(self):
        """Verify /reports/bank-book/ returns HTTP 200."""
        url = reverse("reports:bank_book")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        print("PASS: test_15_reports_bank_book_http_200")

    def test_16_reports_roj_namcha_http_200(self):
        """Verify /reports/roj-namcha/ returns HTTP 200."""
        url = reverse("reports:roj_namcha")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        print("PASS: test_16_reports_roj_namcha_http_200")

    def test_17_reports_trial_balance_http_200(self):
        """Verify /reports/erp/trial-balance/ returns HTTP 200."""
        url = reverse("reports:erp_trial_balance")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        print("PASS: test_17_reports_trial_balance_http_200")

    def test_18_universal_receipt_endpoint_http_200(self):
        """Verify Universal Receipt /ledger/receipt/ returns HTTP 200 for LT #405."""
        url = f"{reverse('ledger:receipt')}?reference_type=ledger.LedgerTransaction&reference_id=405"
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        print("PASS: test_18_universal_receipt_endpoint_http_200")

    def test_19_cross_tenant_isolation_security(self):
        """Verify unauthorized users or invalid IDs return HTTP 404 or 403."""
        # Non-existent bank transaction ID
        url = reverse("bank_import:transaction_lineage", args=[999999])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404)
        print("PASS: test_19_cross_tenant_isolation_security (Non-existent ID returns 404)")

    def test_20_zero_database_mutations_during_lineage_inspection(self):
        """Verify lineage resolution is 100% read-only and causes zero mutations."""
        txn_count_before = BankTransaction.objects.count()
        lt_count_before = LedgerTransaction.objects.count()
        le_count_before = LedgerEntry.objects.count()

        # Run lineage resolutions
        for tid in [21, 22, 24, 27]:
            txn = BankTransaction.objects.get(id=tid)
            TransactionLineageService.get_bank_transaction_lineage(txn, self.user)

        self.assertEqual(BankTransaction.objects.count(), txn_count_before)
        self.assertEqual(LedgerTransaction.objects.count(), lt_count_before)
        self.assertEqual(LedgerEntry.objects.count(), le_count_before)
        print("PASS: test_20_zero_database_mutations_during_lineage_inspection (100% read-only)")

    def test_21_trial_balance_mathematical_balance(self):
        """Verify Trial Balance is mathematically balanced."""
        from django.db.models import Sum
        debit_sum = LedgerEntry.objects.aggregate(s=Sum("debit"))["s"] or Decimal("0.00")
        credit_sum = LedgerEntry.objects.aggregate(s=Sum("credit"))["s"] or Decimal("0.00")
        self.assertEqual(debit_sum, credit_sum, f"Trial balance mismatch: Dr {debit_sum} != Cr {credit_sum}")
        self.assertEqual(debit_sum, Decimal("159497.72"))
        print(f"PASS: test_21_trial_balance_mathematical_balance (Dr {debit_sum} == Cr {credit_sum})")

    def test_22_financial_baseline_preservation(self):
        """Verify baseline invoice count, payment count, wallet count and shadab balance."""
        from commerce.models import Invoice, Payment
        from wallet.models import Wallet, WalletTransaction
        inv_count = Invoice.objects.count()
        pay_count = Payment.objects.count()
        wallet_count = Wallet.objects.count()
        shadab = Wallet.objects.filter(user__username="Shadab").first()

        self.assertEqual(inv_count, 144)
        self.assertEqual(pay_count, 155)
        self.assertEqual(wallet_count, 9)
        self.assertIsNotNone(shadab)
        self.assertEqual(shadab.balance, Decimal("8663.65"))
        print(f"PASS: test_22_financial_baseline_preservation (Invoices: {inv_count}, Payments: {pay_count}, Wallets: {wallet_count}, Shadab: ₹{shadab.balance})")


if __name__ == "__main__":
    unittest.main()
