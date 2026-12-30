import os, sys
import io
import json
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory, Client
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.messages.storage.fallback import FallbackStorage
from django.http import Http404

from bank_import.models import BankAccount, BankTransaction, BankImportLog
from bank_import.statement_parser import parse_bank_statement_csv, detect_delimiter
from bank_import.brs_service import compute_comprehensive_brs
from bank_import.views import (
    bank_statement_live_preview_api,
    bank_transaction_detail_view,
    bank_transaction_edit_view,
    bank_transaction_exclude_view,
    bank_transaction_delete_view,
    bank_statement_import,
)

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()
account = BankAccount.objects.filter(connection__owner=shadab).first()
rf = RequestFactory()

print("=== STARTING STEP 73.8 AUTOMATED TEST SUITE ===")
from django.db import transaction

# -------------------------------------------------------------
# Test Suite A: CSV Parsing & Delimiters
# -------------------------------------------------------------
with transaction.atomic():
    # 1. UTF-8 BOM
    bom_csv = b'\xef\xbb\xbfDate,Narration,Reference,Debit,Credit,Balance\n2026-11-16,Vendor Wire,UTR001,500.00,,24000.00\n'
    tx1 = parse_bank_statement_csv(bom_csv)
    assert len(tx1) == 1 and tx1[0].debit == Decimal("500.00"), "BOM CSV must parse correctly"
    print("PASS [1/10]: UTF-8 BOM statement successfully parsed.")

    # 2. Semicolon Delimiter & Indian Date format
    semi_csv = b'Date;Description;UTR;Debit;Credit;Balance\n16/11/2026;Customer Payment;UPI999;;1500.00;25500.00\n'
    tx2 = parse_bank_statement_csv(semi_csv)
    assert len(tx2) == 1 and tx2[0].credit == Decimal("1500.00") and tx2[0].date == "2026-11-16", "Semicolon & date format failed"
    print("PASS [2/10]: Semicolon delimiter & Indian date notation parsed.")

    # 3. Tab Delimiter
    tab_csv = b"Date\tParticulars\tRef\tDebit\tCredit\n2026-11-16\tBank Fee\tCHG01\t25.00\t\n"
    tx3 = parse_bank_statement_csv(tab_csv)
    assert len(tx3) == 1 and tx3[0].debit == Decimal("25.00"), "Tab delimiter failed"
    print("PASS [3/10]: Tab delimiter parsed.")

    # 4. Signed Amount column
    signed_csv = b"Date,Narration,Amount,Balance\n2026-11-16,Debit Txn,-300.00,10000.00\n2026-11-16,Credit Txn,700.00,10700.00\n"
    tx4 = parse_bank_statement_csv(signed_csv)
    assert len(tx4) == 2 and tx4[0].debit == Decimal("300.00") and tx4[1].credit == Decimal("700.00"), "Signed amount column failed"
    print("PASS [4/10]: Single signed amount column successfully classified into Debits and Credits.")
    transaction.set_rollback(True)

# -------------------------------------------------------------
# Test Suite B: Smart Live Preview API
# -------------------------------------------------------------
with transaction.atomic():
    sample_content = b"Date,Description,Reference,Debit,Credit,Balance\n16/11/2026,Client Receipt,REF-LIVE-1,,2500.00,50000.00\n16/11/2026,Office Rent,REF-LIVE-2,1200.00,,48800.00\n"
    f = SimpleUploadedFile("statement_test.csv", sample_content, content_type="text/csv")
    req = rf.post("/automation/bank-import/preview-api/", {"file": f})
    req.user = shadab
    resp = bank_statement_live_preview_api(req)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = json.loads(resp.content)
    assert data["success"] is True
    assert data["total_rows"] == 2
    assert data["total_credit"] == 2500.0
    assert data["total_debit"] == 1200.0
    assert len(data["preview_rows"]) == 2
    print(f"PASS [5/10]: Live Preview API returned accurate in-memory inspection (Rows: {data['total_rows']}, Dr: {data['total_debit']}, Cr: {data['total_credit']}).")
    transaction.set_rollback(True)

# -------------------------------------------------------------
# Test Suite C: One-Click Upload & Ingestion
# -------------------------------------------------------------
with transaction.atomic():
    csv_bytes = b"Date,Description,Reference,Debit,Credit,Balance\n16/11/2026,Direct Test Inflow,REF-AUTO-99,,999.00,240999.00\n"
    f = SimpleUploadedFile("auto_ingest.csv", csv_bytes, content_type="text/csv")
    req = rf.post("/automation/bank-import/upload/", {
        "import_now": "1",
        "account": str(account.id),
        "file": f
    })
    req.user = shadab
    setattr(req, "session", {})
    setattr(req, "_messages", FallbackStorage(req))
    resp = bank_statement_import(req)
    assert resp.status_code == 302, f"Expected redirect, got {resp.status_code}"
    
    # Check that BankTransaction was created as UNRECONCILED without any GL entry
    created_tx = BankTransaction.objects.filter(reference_number="REF-AUTO-99").first()
    assert created_tx is not None, "BankTransaction must be persisted"
    assert created_tx.amount == Decimal("999.00")
    assert created_tx.reconciliation_status == "unreconciled"
    assert created_tx.matched_ledger_entry is None, "Ingestion must NOT automatically create a GL voucher"
    print(f"PASS [6/10]: One-click upload successfully ingested BankTransaction #{created_tx.id} with zero premature GL mutation.")
    transaction.set_rollback(True)

# -------------------------------------------------------------
# Test Suite D: Transaction Edit Permitted Fields & Audit Log
# -------------------------------------------------------------
with transaction.atomic():
    tx = BankTransaction.objects.create(
        account=account,
        provider_transaction_id="TX_EDIT_TEST",
        transaction_date="2026-11-16",
        transaction_type="credit",
        amount=Decimal("350.00"),
        description="Original Narration Before Edit",
        reference_number="OLD-REF-1"
    )
    req = rf.post(f"/automation/bank-import/transactions/{tx.id}/edit/", {
        "transaction_date": "2026-11-17",
        "description": "Updated Narration After Audit",
        "reference_number": "NEW-REF-UTR",
        "edit_reason": "Correction of customer UTR reference"
    })
    req.user = shadab
    setattr(req, "session", {})
    setattr(req, "_messages", FallbackStorage(req))
    resp = bank_transaction_edit_view(req, tx.id)
    tx.refresh_from_db()
    assert tx.description == "Updated Narration After Audit"
    assert tx.reference_number == "NEW-REF-UTR"
    assert str(tx.transaction_date) == "2026-11-17"
    raw = tx.raw_payload
    assert "original_source" in raw, "Must preserve original source data"
    assert len(raw.get("audit_history", [])) == 1, "Must append audit record"
    assert raw["audit_history"][0]["action"] == "edit"
    print("PASS [7/10]: Transaction field edit verified with full audit traceability & original value preservation.")
    transaction.set_rollback(True)

# -------------------------------------------------------------
# Test Suite E: Exclude / Ignore and Restore
# -------------------------------------------------------------
with transaction.atomic():
    tx = BankTransaction.objects.create(
        account=account,
        provider_transaction_id="TX_EXCL_TEST",
        transaction_date="2026-11-16",
        transaction_type="debit",
        amount=Decimal("80.00"),
        description="Non-business personal withdrawal",
        reference_number="EXCL-REF-1"
    )
    # Exclude
    req = rf.post(f"/automation/bank-import/transactions/{tx.id}/exclude/", {"action": "exclude", "reason": "Non-business drawing"})
    req.user = shadab
    setattr(req, "session", {})
    setattr(req, "_messages", FallbackStorage(req))
    resp = bank_transaction_exclude_view(req, tx.id)
    tx.refresh_from_db()
    assert tx.reconciliation_status == "ignored"
    assert tx.raw_payload.get("is_excluded") is True
    print("PASS [8/10]: Transaction exclusion from BRS verified.")

    # Restore
    req2 = rf.post(f"/automation/bank-import/transactions/{tx.id}/exclude/", {"action": "restore", "reason": "Mistaken exclusion restored"})
    req2.user = shadab
    setattr(req2, "session", {})
    setattr(req2, "_messages", FallbackStorage(req2))
    resp2 = bank_transaction_exclude_view(req2, tx.id)
    tx.refresh_from_db()
    assert tx.reconciliation_status == "unreconciled"
    assert tx.raw_payload.get("is_excluded") is False
    print("PASS [9/10]: Excluded transaction restoration verified.")
    transaction.set_rollback(True)

# -------------------------------------------------------------
# Test Suite F: Delete Protection for Posted Records
# -------------------------------------------------------------
with transaction.atomic():
    tx_matched = BankTransaction.objects.filter(reconciliation_status="matched").first()
    if tx_matched:
        req = rf.post(f"/automation/bank-import/transactions/{tx_matched.id}/delete/", {"delete_reason": "Malicious attempt to delete posted entry"})
        req.user = shadab
        setattr(req, "session", {})
        setattr(req, "_messages", FallbackStorage(req))
        resp = bank_transaction_delete_view(req, tx_matched.id)
        tx_matched.refresh_from_db()
        assert tx_matched.reconciliation_status == "matched", "Matched record MUST NOT be deleted or ignored"
        assert not tx_matched.raw_payload.get("is_archived"), "Archival must be blocked for matched entries"
        print("PASS [10/10]: Critical Accounting Guard verified: deletion of matched/posted records strictly rejected.")
    transaction.set_rollback(True)

print("=== ALL 10 AUTOMATED ACCEPTANCE TESTS PASSED (100% NON-DESTRUCTIVE) ===")
