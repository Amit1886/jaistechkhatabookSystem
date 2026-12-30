import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from decimal import Decimal
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from bank_import.models import BankAccount, BankTransaction, BankImportLog
from bank_import.views import bank_statement_import, manual_match_transaction_view
from ledger.models import LedgerEntry

User = get_user_model()
user = User.objects.filter(is_superuser=True).first() or User.objects.first()
account = BankAccount.objects.filter(connection__owner=user, connection__bank__bank_code="HDFC").first()

rf = RequestFactory()

print("=== TEST 1: STATEMENT IMPORT DOES NOT POST AUTOMATIC GL ENTRIES ===")
tb_dr_before = LedgerEntry.objects.all().count()

csv_content = b"""Date,Description,Reference,Debit,Credit,Balance
2026-11-15,NEW-IMPORT-TEST-ROW-1,REF-NEW-001,0.00,500.00,245500.00
"""
upload_file = SimpleUploadedFile("governance_test.csv", csv_content, content_type="text/csv")
req_preview = rf.post("/automation/bank-import/upload/", data={"file": upload_file, "account": str(account.id)})
req_preview.user = user
setattr(req_preview, "session", {})
setattr(req_preview, "_messages", FallbackStorage(req_preview))
bank_statement_import(req_preview)

log = BankImportLog.objects.filter(owner=user).order_by("-id").first()
req_confirm = rf.post("/automation/bank-import/upload/", data={
    "confirm": "1",
    "bulk_token": str(log.id),
    "target_account_id": str(account.id)
})
req_confirm.user = user
setattr(req_confirm, "session", {})
setattr(req_confirm, "_messages", FallbackStorage(req_confirm))
bank_statement_import(req_confirm)

tb_dr_after = LedgerEntry.objects.all().count()
print(f"LedgerEntry count before import: {tb_dr_before}, after import: {tb_dr_after}")
assert tb_dr_before == tb_dr_after, "FAILED: Statement import must NOT create LedgerEntry records!"
print("PASS: Zero GL entries created on statement import.")

# Verify BankTransaction created in unreconciled status
new_bt = BankTransaction.objects.filter(reference_number="REF-NEW-001").first()
assert new_bt is not None, "BankTransaction must be persisted"
assert new_bt.reconciliation_status == "unreconciled", f"Status must be unreconciled, got {new_bt.reconciliation_status}"
print(f"PASS: BankTransaction #{new_bt.id} created with status '{new_bt.reconciliation_status}'.")

print("\n=== TEST 2: AUTHORIZED MANUAL APPROVAL POSTS EXACTLY ONE BALANCED VOUCHER ===")
req_approve = rf.post(f"/automation/bank-import/reconcile/{new_bt.id}/action/", data={
    "action": "approve_post",
    "notes": "Verified vendor payment statement voucher"
})
req_approve.user = user
setattr(req_approve, "session", {})
setattr(req_approve, "_messages", FallbackStorage(req_approve))
manual_match_transaction_view(req_approve, new_bt.id)

new_bt.refresh_from_db()
print(f"After approval: Status={new_bt.reconciliation_status}, MatchedEntry={new_bt.matched_ledger_entry}")
assert new_bt.reconciliation_status == "matched", "Status must be matched"
assert new_bt.matched_ledger_entry is not None, "Matched ledger entry must be set"
voucher = new_bt.matched_ledger_entry.transaction
print(f"Voucher ID: {voucher.id}, Entries: {voucher.entries.count()}")
dr_v = sum(e.debit for e in voucher.entries.all())
cr_v = sum(e.credit for e in voucher.entries.all())
print(f"Voucher debits: {dr_v}, credits: {cr_v}, Balanced: {dr_v == cr_v}")
assert dr_v == cr_v == Decimal("500.00"), "Voucher must be perfectly balanced"
print("PASS: Exactly one balanced voucher posted upon authorized approval.")

print("\n=== TEST 3: REPEATED APPROVAL IS IDEMPOTENT (NO DUPLICATE GL POSTING) ===")
entries_count_before = LedgerEntry.objects.count()
req_repeat = rf.post(f"/automation/bank-import/reconcile/{new_bt.id}/action/", data={"action": "approve_post"})
req_repeat.user = user
setattr(req_repeat, "session", {})
setattr(req_repeat, "_messages", FallbackStorage(req_repeat))
manual_match_transaction_view(req_repeat, new_bt.id)
entries_count_after = LedgerEntry.objects.count()
assert entries_count_before == entries_count_after, "FAILED: Repeated approval must not create duplicate vouchers"
print("PASS: Repeated approval is strictly idempotent.")

# Clean up this isolated single test transaction and its voucher to leave production clean
voucher.entries.all().delete()
voucher.delete()
new_bt.delete()
log.delete()
print("\nCleaned up test transaction and voucher successfully.")
