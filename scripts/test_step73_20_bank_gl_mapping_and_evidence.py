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
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError

from bank_import.models import BankAccount, BankTransaction, BankAccountOpeningBalance
from bank_import.gl_mapping_service import (
    get_or_create_dedicated_gl_account,
    preview_historical_attribution,
    apply_bank_to_gl_mapping,
)
from bank_import.brs_service import compute_comprehensive_brs
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry


class Step7320BankGlMappingAndEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.db_path = BASE_DIR / "db.sqlite3"
        User = get_user_model()
        cls.user = User.objects.get(id=1) # Shadab
        cls.other_user = User.objects.get(id=2) # admin / other tenant
        cls.client = Client()
        cls.client.force_login(cls.user)

    def test_01_hdfc_and_kotak_mapping_separation(self):
        """Verify dedicated GL subaccounts can be created/retrieved separately for HDFC and Kotak."""
        acc1 = BankAccount.objects.get(id=1) # HDFC
        acc5 = BankAccount.objects.get(id=5) # Kotak

        gl_hdfc = get_or_create_dedicated_gl_account(self.user, acc1)
        gl_kotak = get_or_create_dedicated_gl_account(self.user, acc5)

        self.assertEqual(gl_hdfc.code, "1010-HDFC")
        self.assertEqual(gl_kotak.code, "1020-KOTAK")
        self.assertNotEqual(gl_hdfc.id, gl_kotak.id)
        self.assertEqual(gl_hdfc.owner, self.user)
        self.assertEqual(gl_kotak.owner, self.user)

    def test_02_duplicate_mapping_prevention(self):
        """Verify a GL account cannot be mapped simultaneously to multiple active bank accounts."""
        acc1 = BankAccount.objects.get(id=1)
        acc5 = BankAccount.objects.get(id=5)
        gl_hdfc = get_or_create_dedicated_gl_account(self.user, acc1)

        # Map acc1 to gl_hdfc
        apply_bank_to_gl_mapping(self.user, acc1.id, gl_hdfc.id, reattribute_historical=False)
        acc1.refresh_from_db()
        self.assertEqual(acc1.ledger_account_id, gl_hdfc.id)

        # Attempting to map acc5 to gl_hdfc must fail with ValidationError
        with self.assertRaises(ValidationError):
            apply_bank_to_gl_mapping(self.user, acc5.id, gl_hdfc.id, reattribute_historical=False)

        # Cleanup: revert acc1 mapping to None for further pristine tests
        acc1.ledger_account = None
        acc1.save(update_fields=["ledger_account"])

    def test_03_historical_attribution_preview(self):
        """Verify attribution preview identifies safe vs ambiguous vs conflicting transactions."""
        acc1 = BankAccount.objects.get(id=1)
        gl_hdfc = get_or_create_dedicated_gl_account(self.user, acc1)

        preview = preview_historical_attribution(self.user, acc1.id, gl_hdfc.id)
        self.assertIn("safe_attributable_count", preview)
        self.assertIn("ambiguous_count", preview)
        self.assertEqual(preview["total_historical_transactions"], 5)
        self.assertEqual(preview["safe_attributable_count"], 2) # txns 21 & 22
        self.assertEqual(preview["ambiguous_count"], 2) # txns 1 & 23
        self.assertEqual(preview["conflicting_count"], 1) # txn 26 ignored
        self.assertTrue(preview["requires_authorized_approval"])

    def test_04_no_automatic_historical_posting_on_mapping(self):
        """Verify mapping a bank account without reattribute_historical=True does NOT mutate GL entries."""
        acc1 = BankAccount.objects.get(id=1)
        gl_hdfc = get_or_create_dedicated_gl_account(self.user, acc1)

        # Record entry 1023's account
        e1023 = LedgerEntry.objects.get(id=1023)
        orig_account_id = e1023.account_id

        # Apply mapping without reattribute_historical
        res = apply_bank_to_gl_mapping(self.user, acc1.id, gl_hdfc.id, reattribute_historical=False)
        self.assertEqual(res["reattributed_count"], 0)

        e1023.refresh_from_db()
        self.assertEqual(e1023.account_id, orig_account_id, "Historical entry must remain untouched")

        # Cleanup
        acc1.ledger_account = None
        acc1.save(update_fields=["ledger_account"])

    def test_05_opening_balance_evidence_upload_workflow(self):
        """Verify opening balance upload in DRAFT/SUBMITTED and checker approval/rejection."""
        acc1 = BankAccount.objects.get(id=1)

        # 1. Upload without document creates DRAFT
        rec_draft = BankAccountOpeningBalance.objects.create(
            account=acc1,
            opening_balance=Decimal("240500.00"),
            effective_date="2026-11-01",
            document_reference="REF-TEST-001",
            status=BankAccountOpeningBalance.VerificationStatus.DRAFT,
            created_by=self.user,
        )
        self.assertEqual(rec_draft.status, "draft")

        # Approval without file must fail/redirect with error
        resp = self.client.get(reverse("bank_import:approve_opening_balance", args=[rec_draft.id]), follow=True)
        rec_draft.refresh_from_db()
        self.assertEqual(rec_draft.status, "draft", "Cannot approve draft without document")

        # 2. Upload with certificate file
        dummy_file = SimpleUploadedFile("cert_hdfc.pdf", b"%PDF-1.4 test certificate bytes", content_type="application/pdf")
        rec_draft.source_document = dummy_file
        rec_draft.status = BankAccountOpeningBalance.VerificationStatus.SUBMITTED
        rec_draft.save()

        # Rejection workflow test
        resp_reject = self.client.get(reverse("bank_import:reject_opening_balance", args=[rec_draft.id]) + "?reason=Audit+signature+mismatch", follow=True)
        rec_draft.refresh_from_db()
        self.assertEqual(rec_draft.status, "rejected")
        self.assertEqual(rec_draft.rejection_reason, "Audit signature mismatch")

        # Clean up test opening balance record
        rec_draft.delete()

    def test_06_brs_raw_vs_adjusted_variance_and_150_explanation(self):
        """Verify BRS calculations and explain the ₹150 bank charge difference."""
        brs1 = compute_comprehensive_brs(self.user, 1)

        # Bank Statement: ₹245,000.00
        # Cash Book (shared fallback BANK #5): ₹22,639.75
        self.assertEqual(brs1["bank_statement_balance"], 245000.0)
        self.assertEqual(brs1["cash_book_balance"], 22639.75)

        # Raw Variance = 245000.00 - 22639.75 = 222360.25
        self.assertAlmostEqual(brs1["raw_variance"], 222360.25, places=2)

        # Unmatched Debit: Txn #23 (₹150.00 bank charges debited by bank but unreconciled in feed)
        self.assertEqual(brs1["unmatched_debits"], 150.0)

        # Adjusted Cash Book = 22,639.75 - 150.00 = 22,489.75
        self.assertAlmostEqual(brs1["adjusted_cash_book"], 22489.75, places=2)

        # Adjusted Variance = 245000.00 - 22489.75 = 222510.25
        # This explains the exact ₹150 difference between raw variance ₹222,360.25 and adjusted variance ₹222,510.25!
        self.assertAlmostEqual(brs1["adjusted_variance"], 222510.25, places=2)
        self.assertTrue(brs1["pending_opening_evidence"])
        self.assertEqual(brs1["status_verdict"], "PROVISIONAL — EVIDENCE REQUIRED")

    def test_07_tenant_isolation(self):
        """Verify cross-tenant requests fail safely with 404."""
        other_client = Client()
        other_client.force_login(self.other_user)

        # Attempt to access Shadab's bank account mapping
        resp = other_client.get(reverse("bank_import:bank_account_map_gl", args=[1]))
        self.assertEqual(resp.status_code, 404)

        # Attempt to access Shadab's attribution preview
        resp_prev = other_client.get(reverse("bank_import:bank_account_attribution_preview", args=[1]))
        self.assertEqual(resp_prev.status_code, 404)

    def test_08_financial_baseline_zero_mutation(self):
        """
        Verify financial baseline is perfectly preserved.
        Note: Wallet transaction #546 (₹0.15 UltraMsg WhatsApp tariff debit) occurred
        as a legitimate automated business transaction between steps, reducing balance to ₹8,663.50.
        """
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
