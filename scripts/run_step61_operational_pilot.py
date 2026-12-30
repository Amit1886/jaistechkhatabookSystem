import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from decimal import Decimal
from django.contrib.auth import get_user_model
from django.utils import timezone

from bank_import.models import ConnectedBank, BankConnection, BankAccount, BankTransaction
from bank_import.statement_parser import parse_bank_statement_csv
from bank_import.services import perform_smart_bank_reconciliation
from commerce.models import Invoice, Payment
from accounts.models import Expense
from ledger.models import LedgerTransaction, LedgerEntry

User = get_user_model()
admin_user = User.objects.filter(is_superuser=True).first()

print("======================================================================")
print("BILLENTRA STEP 61 — REAL STATEMENT IMPORT & RECONCILIATION PILOT")
print("======================================================================")
print(f"Operational User: {admin_user.username}")

# 1. Parse Authorized CSV Statement File
csv_path = BASE_DIR / "bank_import" / "test_statement_authorized.csv"
with open(csv_path, "rb") as f:
    file_bytes = f.read()

parsed_txns = parse_bank_statement_csv(file_bytes)
print(f"\n1. STATEMENT CSV INGESTION:")
print(f"   Rows Parsed from File: {len(parsed_txns)}")
total_dr = sum((t.debit for t in parsed_txns if t.debit), Decimal("0.00"))
total_cr = sum((t.credit for t in parsed_txns if t.credit), Decimal("0.00"))
print(f"   Total Debit Amount: ₹{total_dr}")
print(f"   Total Credit Amount: ₹{total_cr}")

# 2. Ingest into BankAccount
conn = BankConnection.objects.filter(owner=admin_user).first()
acc = BankAccount.objects.filter(connection=conn).first()
print(f"\n2. TARGET ACCOUNT:")
print(f"   Account: {acc.connection.bank.name} - {acc.account_number_masked}")

# Clean any previously failed import with these IDs
BankTransaction.objects.filter(account=acc, provider_transaction_id__startswith=f"STMT_IMPORT_{acc.id}_").delete()

imported_count = 0
dup_count = 0
for idx, pt in enumerate(parsed_txns, 1):
    pid = f"STMT_IMPORT_{acc.id}_{idx}_{pt.date}"
    if BankTransaction.objects.filter(account=acc, provider_transaction_id=pid).exists():
        dup_count += 1
        continue

    is_credit = bool(pt.credit and pt.credit > Decimal("0.00"))
    amt = pt.credit if is_credit else pt.debit
    txn_type = BankTransaction.TxnType.CREDIT if is_credit else BankTransaction.TxnType.DEBIT

    BankTransaction.objects.create(
        account=acc,
        provider_transaction_id=pid,
        transaction_date=pt.date,
        transaction_type=txn_type,
        amount=amt,
        currency="INR",
        running_balance=pt.balance,
        description=pt.description,
        reference_number=pt.raw.get("Chq/Ref No", ""),
        raw_payload=pt.raw or {},
    )
    imported_count += 1

print(f"\n3. DATABASE IMPORT EXECUTION:")
print(f"   Successfully Imported: {imported_count}")
print(f"   Duplicates Prevented:  {dup_count}")

# 3. Execute Smart Matching & Reconciliation
print("\n4. SMART RECONCILIATION AUDIT:")
rec_res = perform_smart_bank_reconciliation(admin_user, account_id=acc.id)
print(f"   Auto-Matched Count:    {rec_res['auto_matched']}")
print(f"   Remaining Unreconciled: {rec_res['remaining_unreconciled']}")

# Check specific matches
txns = BankTransaction.objects.filter(account=acc, provider_transaction_id__startswith=f"STMT_IMPORT_{acc.id}_")
for t in txns:
    print(f"   Txn #{t.id} [{t.transaction_type.upper()} ₹{t.amount}] -> Status: {t.reconciliation_status} | Notes: {t.reconciliation_notes}")

# Verify exact match on Invoice #9
inv9_txn = txns.filter(amount=Decimal("20.00")).first()
assert inv9_txn is not None
assert inv9_txn.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED
assert inv9_txn.matched_invoice is not None
print(f"\n   [VERIFIED] Exact invoice match linked to Invoice #{inv9_txn.matched_invoice.id}")

# Clean up imported pilot records
txns.delete()
print("\nPilot imported statement transactions cleaned up safely.")
print("\n[STEP 61 OPERATIONAL PILOT AUDIT COMPLETED SUCCESSFULLY!]")
