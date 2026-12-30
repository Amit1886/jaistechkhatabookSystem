import os
import sys
import csv
import sqlite3
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse


class Step7319AcceptanceAndBrsEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.db_path = BASE_DIR / "db.sqlite3"
        User = get_user_model()
        cls.user = User.objects.filter(is_superuser=True).first() or User.objects.first()
        cls.client = Client()
        cls.client.force_login(cls.user)

    def test_01_route_classification_completeness(self):
        """Verify 1,068 routes cataloged and categorized in BILLENTRA_STEP73_19_ROUTE_CLASSIFICATION.csv"""
        csv_path = BASE_DIR / "BILLENTRA_STEP73_19_ROUTE_CLASSIFICATION.csv"
        self.assertTrue(csv_path.exists(), "Route classification CSV must exist")
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = list(csv.DictReader(f))
        self.assertEqual(len(reader), 1068, "Must contain exactly 1,068 routes")
        
        # Verify valid granular categories exist
        valid_cats = {
            "INTERACTIVE_LIST", "INTERACTIVE_DETAIL", "FORM_CREATE_EDIT", 
            "ACTION_POST", "REPORT_STATEMENT", "API_REST", "PRINT_DOCUMENT", 
            "API_REPORTING", "WEBHOOK_EXTERNAL", "EXPORT_DOWNLOAD", "AUTH_SERVICE"
        }
        for r in reader:
            self.assertIn(r["Classification"], valid_cats)

    def test_02_purchase_side_lineage_no_test_data(self):
        """Verify Purchase-Side Lineage is strictly classified as NO TEST DATA due to 0 purchase orders"""
        con = sqlite3.connect(self.db_path)
        cur = con.cursor()
        cur.execute("SELECT COUNT(*) FROM commerce_order WHERE order_type = 'PURCHASE'")
        po_count = cur.fetchone()[0]
        con.close()
        self.assertEqual(po_count, 0, "Zero purchase orders must exist in baseline data")

    def test_03_brs_evidence_status_file(self):
        """Verify BILLENTRA_STEP73_19_BRS_EVIDENCE_STATUS.csv exists and accounts #1 and #5 are provisional"""
        csv_path = BASE_DIR / "BILLENTRA_STEP73_19_BRS_EVIDENCE_STATUS.csv"
        self.assertTrue(csv_path.exists(), "BRS Evidence CSV must exist")
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = list(csv.DictReader(f))
        self.assertEqual(len(reader), 2)
        
        acc1 = next(r for r in reader if r["Bank_Account_ID"] == "1")
        acc5 = next(r for r in reader if r["Bank_Account_ID"] == "5")
        
        self.assertEqual(acc1["BRS_Evidence_Verdict"], "PROVISIONAL — EVIDENCE REQUIRED")
        self.assertEqual(acc5["BRS_Evidence_Verdict"], "PROVISIONAL — EVIDENCE REQUIRED")
        self.assertEqual(acc1["Opening_Balance_Status"], "CERTIFICATE_MISSING")
        self.assertEqual(acc5["Opening_Balance_Status"], "CERTIFICATE_MISSING")

    def test_04_ledger_statement_default_behavior(self):
        """Verify reports:erp_ledger_statement requires account selection and returns 404 for invalid account"""
        # 1. No account filter provided
        resp_no_acc = self.client.get(reverse("reports:erp_ledger_statement"))
        self.assertEqual(resp_no_acc.status_code, 200)
        data_no_acc = resp_no_acc.json()
        self.assertEqual(data_no_acc["status"], "selection_required")
        self.assertIn("Please select a General Ledger Account", data_no_acc["message"])
        self.assertGreater(len(data_no_acc["available_accounts"]), 0)

        # 2. Specific valid account provided
        resp_valid = self.client.get(reverse("reports:erp_ledger_statement") + "?account_id=5")
        self.assertEqual(resp_valid.status_code, 200)
        data_valid = resp_valid.json()
        self.assertEqual(data_valid["status"], "success")
        self.assertEqual(data_valid["account"]["id"], 5)
        self.assertEqual(data_valid["account"]["code"], "BANK")

        # 3. Invalid account ID provided
        resp_invalid = self.client.get(reverse("reports:erp_ledger_statement") + "?account_id=999999")
        self.assertEqual(resp_invalid.status_code, 404)
        data_invalid = resp_invalid.json()
        self.assertEqual(data_invalid["status"], "error")

    def test_05_financial_baseline_zero_mutation(self):
        """Verify financial baseline is perfectly preserved without mutation"""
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
        self.assertEqual(cur.fetchone()[0], 545)
        
        cur.execute("SELECT balance FROM wallet_wallet WHERE user_id = (SELECT id FROM accounts_user WHERE username='Shadab')")
        self.assertAlmostEqual(float(cur.fetchone()[0]), 8663.65, places=2)
        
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
