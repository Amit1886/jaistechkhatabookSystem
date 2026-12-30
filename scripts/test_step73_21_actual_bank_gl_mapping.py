import os
import sys
import unittest
from decimal import Decimal
from pathlib import Path
import sqlite3

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.core.exceptions import ValidationError

from bank_import.models import BankAccount, BankTransaction, BankAccountOpeningBalance
from bank_import.gl_mapping_service import (
    get_or_create_dedicated_gl_account,
    preview_historical_attribution,
    apply_bank_to_gl_mapping,
)
from bank_import.brs_service import compute_comprehensive_brs
from bank_import.services import post_bank_charge_expense
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry


class Step7321ActualBankGlMappingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.db_path = BASE_DIR / "db.sqlite3"
        User = get_user_model()
        cls.user = User.objects.get(id=1) # Shadab
        cls.other_user = User.objects.get(id=2) # admin / other tenant
        cls.client = Client()
        cls.client.force_login(cls.user)

    def test_01_actual_hdfc_mapping_persistence(self):
        """Verify HDFC Bank Account #1 is persisted and mapped to dedicated GL account 1010-HDFC."""
        acc1 = BankAccount.objects.select_related("ledger_account").get(id=1)
        self.assertIsNotNone(acc1.ledger_account)
        self.assertEqual(acc1.ledger_account.code, "1010-HDFC")
        self.assertEqual(acc1.ledger_account.owner_id, 1)

    def test_02_actual_kotak_mapping_persistence(self):
        """Verify Kotak Bank Account #5 is persisted and mapped to dedicated GL account 1020-KOTAK."""
        acc5 = BankAccount.objects.select_related("ledger_account").get(id=5)
        self.assertIsNotNone(acc5.ledger_account)
        self.assertEqual(acc5.ledger_account.code, "1020-KOTAK")
        self.assertEqual(acc5.ledger_account.owner_id, 1)

    def test_03_hdfc_and_kotak_gl_separation(self):
        """Verify HDFC and Kotak have distinct GL account IDs and codes."""
        acc1 = BankAccount.objects.get(id=1)
        acc5 = BankAccount.objects.get(id=5)
        self.assertNotEqual(acc1.ledger_account_id, acc5.ledger_account_id)
        self.assertNotEqual(acc1.ledger_account.code, acc5.ledger_account.code)

    def test_04_duplicate_mapping_rejection(self):
        """Verify attempting to map an active account to an already mapped GL account raises ValidationError."""
        acc1 = BankAccount.objects.get(id=1)
        acc4 = BankAccount.objects.get(id=4) # Another account
        with self.assertRaises(ValidationError):
            apply_bank_to_gl_mapping(self.user, acc4.id, acc1.ledger_account_id, reattribute_historical=False)

    def test_05_tenant_isolation(self):
        """Verify cross-tenant requests return 404."""
        other_client = Client()
        other_client.force_login(self.other_user)
        resp1 = other_client.get(reverse("bank_import:bank_account_map_gl", args=[1]))
        self.assertEqual(resp1.status_code, 404)
        resp2 = other_client.get(reverse("bank_import:bank_account_attribution_preview", args=[1]))
        self.assertEqual(resp2.status_code, 404)

    def test_06_account_wise_brs_calculations_and_no_generic_fallback(self):
        """Verify account-wise BRS uses dedicated GL subaccounts rather than generic GL #5 balance."""
        brs1 = compute_comprehensive_brs(self.user, 1)
        brs5 = compute_comprehensive_brs(self.user, 5)

        self.assertTrue(brs1["is_dedicated_mapping"])
        self.assertTrue(brs5["is_dedicated_mapping"])
        self.assertEqual(brs1["gl_account_name"], "1010-HDFC - HDFC Bank - XXXXXX9821")
        self.assertEqual(brs5["gl_account_name"], "1020-KOTAK - Kotak Mahindra Bank - XXXXXX1088")

        # Dedicated GL balance is ₹0.00 because historical entries have not been blindly reattributed
        self.assertEqual(brs1["cash_book_balance"], 0.0)
        self.assertEqual(brs5["cash_book_balance"], 0.0)

        # Neither account reuses the shared generic GL #5 balance of ₹22,639.75
        self.assertNotEqual(brs1["cash_book_balance"], 22639.75)
        self.assertNotEqual(brs5["cash_book_balance"], 22639.75)

        # Status correctly reports HISTORICAL ATTRIBUTION PENDING
        self.assertEqual(brs1["status_verdict"], "HISTORICAL ATTRIBUTION PENDING")
        self.assertEqual(brs5["status_verdict"], "HISTORICAL ATTRIBUTION PENDING")

    def test_07_historical_attribution_safety(self):
        """Verify historical transactions under GL #5 remain safe and are not bulk-reassigned."""
        e1023 = LedgerEntry.objects.get(id=1023)
        e1026 = LedgerEntry.objects.get(id=1026)
        e1031 = LedgerEntry.objects.get(id=1031)

        # Historical entries are preserved on account 5 until authorized reattribution
        self.assertEqual(e1023.account_id, 5)
        self.assertEqual(e1026.account_id, 5)
        self.assertEqual(e1031.account_id, 5)

    def test_08_hdfc_bank_charge_txn_23_control(self):
        """Verify Txn #23 (₹150 bank charge) remains visible and is not automatically converted to expense."""
        t23 = BankTransaction.objects.get(id=23)
        self.assertEqual(t23.amount, Decimal("150.00"))
        self.assertEqual(t23.transaction_type, "debit")
        self.assertEqual(t23.reconciliation_status, "unreconciled")
        self.assertIsNone(t23.matched_expense)

    def test_09_financial_reports_consistency(self):
        """Verify reports respect dedicated bank GL subaccounts."""
        # 1. Bank Book with dedicated account
        resp_bb = self.client.get(reverse("reports:bank_book") + "?account_id=173")
        self.assertEqual(resp_bb.status_code, 200)

        # 2. ERP Bank Book JSON API
        resp_erp_bb = self.client.get(reverse("reports:erp_bank_book") + "?account_id=173")
        self.assertEqual(resp_erp_bb.status_code, 200)
        data = resp_erp_bb.json()
        self.assertEqual(data["account"]["id"], 173)
        self.assertEqual(data["account"]["code"], "1010-HDFC")

        # 3. Ledger Statement with 1010-HDFC
        resp_ls = self.client.get(reverse("reports:erp_ledger_statement") + "?account_id=173")
        self.assertEqual(resp_ls.status_code, 200)
        self.assertEqual(resp_ls.json()["account"]["code"], "1010-HDFC")

    def test_10_financial_baseline_preservation(self):
        """Verify financial baseline is perfectly preserved without mutation."""
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        
        cur.execute("PRAGMA integrity_check")
        self.assertEqual(cur.fetchone()[0], "ok")
        
        cur.execute("SELECT COUNT(*), SUM(amount) FROM commerce_invoice")
        inv_cnt, inv_sum = cur.fetchone()
        self.assertEqual(inv_cnt, 144)
        self.assertAlmostEqual(float(inv_sum), 89130.36, places=2)
        
        cur.execute("SELECT COUNT(*), SUM(amount) FROM commerce_payment")
        pay_cnt, pay_sum = cur.fetchone()
        self.assertEqual(pay_cnt, 155)
        self.assertAlmostEqual(float(pay_sum), 79156.36, places=2)
        
        cur.execute("SELECT COUNT(*) FROM wallet_wallet")
        self.assertEqual(cur.fetchone()[0], 9)
        
        cur.execute("SELECT COUNT(*) FROM wallet_wallettransaction")
        self.assertEqual(cur.fetchone()[0], 546)
        
        cur.execute("SELECT balance FROM wallet_wallet WHERE user_id = (SELECT id FROM accounts_user WHERE username='Shadab')")
        self.assertAlmostEqual(float(cur.fetchone()[0]), 8663.50, places=2)
        
        cur.execute("SELECT SUM(debit), SUM(credit) FROM ledger_ledgerentry")
        dr, cr = cur.fetchone()
        self.assertAlmostEqual(float(dr), 159497.72, places=2)
        self.assertAlmostEqual(float(cr), 159497.72, places=2)
        
        cur.execute("SELECT COUNT(*) FROM bank_import_bankconnection")
        self.assertEqual(cur.fetchone()[0], 6)
        
        cur.execute("SELECT COUNT(*) FROM bank_import_banktransaction")
        self.assertEqual(cur.fetchone()[0], 709)
        
        con.close()


if __name__ == "__main__":
    unittest.main()
