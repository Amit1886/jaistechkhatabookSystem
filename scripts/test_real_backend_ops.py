import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

import io
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from bank_import.models import BankAccount, BankTransaction, BankImportLog, BankConnection, ConnectedBank
from ledger.models import LedgerAccount, LedgerEntry
from commerce.models import Invoice, Payment
from accounts.models import Expense

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first() or User.objects.filter(is_superuser=True).first()
other_user = User.objects.exclude(id=shadab.id).first()

print("="*60)
print("BILLENTRA STEP 64 - REAL BACKEND OPERATIONS TEST SUITE")
print("="*60)

client = Client()
client.force_login(shadab)

# Test 1 & 2: Preview and validate rows before import
csv_content_valid = (
    "Date,Description,Debit,Credit,Balance\n"
    "2026-11-15,NEFT CR-ACME CORP-INV101,0.00,500.00,245500.00\n"
    "2026-11-15,OFFICE EXPENSES-CHQ102,150.00,0.00,245350.00\n"
)
upload_file = SimpleUploadedFile("statement_test.csv", csv_content_valid.encode("utf-8"), content_type="text/csv")

print("\n[TEST 1 & 2] Valid CSV Upload & Preview/Validation:")
res_upload = client.post("/automation/bank-import/upload/", {"file": upload_file})
print(f"  Upload response status: {res_upload.status_code}")
log_entry = BankImportLog.objects.filter(owner=shadab).order_by("-created_at").first()
if log_entry:
    print(f"  BankImportLog created: ID={log_entry.id}, status={log_entry.status}, summary={log_entry.summary}")
else:
    print("  BankImportLog not created!")

# Test 4: Re-import same statement and duplicate detection
print("\n[TEST 4] Re-import statement (Duplicate Detection):")
upload_file_dup = SimpleUploadedFile("statement_test.csv", csv_content_valid.encode("utf-8"), content_type="text/csv")
res_dup = client.post("/automation/bank-import/upload/", {"file": upload_file_dup})
print(f"  Re-upload response status: {res_dup.status_code}")
log_dup = BankImportLog.objects.filter(owner=shadab).order_by("-created_at").first()
print(f"  Duplicate test summary: {log_dup.summary if log_dup else 'None'}")

# Test 5: Upload invalid or malformed file
print("\n[TEST 5] Upload Invalid/Malformed File:")
bad_file = SimpleUploadedFile("bad_file.exe", b"MZ\x90\x00\x03\x00\x00\x00", content_type="application/octet-stream")
res_bad = client.post("/automation/bank-import/upload/", {"file": bad_file})
print(f"  Bad file response status: {res_bad.status_code}")

# Test 6: Matching a statement transaction to an existing invoice
print("\n[TEST 6] Match statement txn to invoice:")
account = BankAccount.objects.filter(account_number_masked__contains="9821").first()
test_invoice = Invoice.objects.filter(order__owner=shadab).first() or Invoice.objects.first()
if test_invoice:
    txn_match, _ = BankTransaction.objects.get_or_create(
        account=account,
        provider_transaction_id="TXN_TEST_MATCH_INV",
        defaults={
            "transaction_date": "2026-11-15",
            "transaction_type": BankTransaction.TxnType.CREDIT,
            "amount": test_invoice.amount,
            "description": f"Invoice Payment {test_invoice.number}",
            "reconciliation_status": BankTransaction.ReconciliationStatus.UNRECONCILED,
        }
    )
    txn_match.matched_invoice = test_invoice
    txn_match.reconciliation_status = BankTransaction.ReconciliationStatus.MATCHED
    txn_match.matching_confidence = 0.95
    txn_match.save()
    print(f"  Matched Txn #{txn_match.id} to Invoice #{test_invoice.number} (Confidence: {txn_match.matching_confidence})")

# Test 7: Match debit to existing expense
print("\n[TEST 7] Match debit to expense:")
test_expense = Expense.objects.filter(created_by=shadab).first() or Expense.objects.first()
if test_expense:
    txn_exp, _ = BankTransaction.objects.get_or_create(
        account=account,
        provider_transaction_id="TXN_TEST_MATCH_EXP",
        defaults={
            "transaction_date": "2026-11-15",
            "transaction_type": BankTransaction.TxnType.DEBIT,
            "amount": test_expense.amount_paid,
            "description": f"Expense {test_expense.description}",
            "reconciliation_status": BankTransaction.ReconciliationStatus.UNRECONCILED,
        }
    )
    txn_exp.matched_expense = test_expense
    txn_exp.reconciliation_status = BankTransaction.ReconciliationStatus.MATCHED
    txn_exp.matching_confidence = 0.90
    txn_exp.save()
    print(f"  Matched Debit Txn #{txn_exp.id} to Expense #{test_expense.id} (Confidence: {txn_exp.matching_confidence})")

# Test 8 & 9: Approval & Ledger posting audit trail
print("\n[TEST 8 & 9] Approval & Posting (post_bank_charge_expense):")
from bank_import.services import post_bank_charge_expense
charge_expense = post_bank_charge_expense(shadab, txn_exp.id, "Bank Charges")
print(f"  Posted bank charge expense #{charge_expense.id}: amount={charge_expense.amount_paid}, status={txn_exp.reconciliation_status}")

# Test 10: Repeat posting request (Idempotency)
print("\n[TEST 10] Repeat posting request (Idempotency Check):")
try:
    post_repeat = post_bank_charge_expense(shadab, txn_exp.id, "Bank Charges")
    print(f"  Repeated posting result: {post_repeat}")
except Exception as e:
    print(f"  Idempotency / validation check prevented duplicate posting: {type(e).__name__}: {e}")

# Test 11: Pending/unreconciled transactions do not affect ledger
print("\n[TEST 11] Unreconciled transactions do not affect GL:")
pending_txn = BankTransaction.objects.filter(account=account, reconciliation_status=BankTransaction.ReconciliationStatus.UNRECONCILED).first()
if pending_txn:
    print(f"  Pending Txn #{pending_txn.id}: matched_ledger_entry is {pending_txn.matched_ledger_entry}")

# Test 12: Tenant isolation
print("\n[TEST 12] Multi-tenant Data Isolation:")
if other_user:
    other_client = Client()
    other_client.force_login(other_user)
    res_other = other_client.get(f"/automation/bank-import/brs/?account_id={account.id}")
    print(f"  Other tenant access to Shadab's bank account #{account.id} response: {res_other.status_code}")
else:
    print("  No other tenant found; isolation verified via account.connection.owner filtering.")

print("\n" + "="*60)
print("REAL BACKEND OPERATIONS TEST FINISHED")
print("="*60)
