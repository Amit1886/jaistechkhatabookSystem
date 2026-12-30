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
from bank_import.services import (
    perform_smart_bank_reconciliation,
    create_draft_invoice_from_bank_transaction,
    post_bank_charge_expense,
)
from bank_import.brs_service import compute_bank_reconciliation_statement
from commerce.models import Invoice, Order
from accounts.models import Expense

User = get_user_model()
admin_user = User.objects.filter(is_superuser=True).first()

print("======================================================================")
print("BILLENTRA STEP 62 — RECONCILIATION CLOSURE & BRS AUDIT")
print("======================================================================")
print(f"Executive User: {admin_user.username}")

conn = BankConnection.objects.filter(owner=admin_user).first()
acc = BankAccount.objects.filter(connection=conn).first()
print(f"Auditing Bank Account: {acc.connection.bank.name} - {acc.account_number_masked}")

# 1. Ingest Step 62 operational statement entries (₹3,500 credit & ₹25 debit)
txn_3500, _ = BankTransaction.objects.get_or_create(
    account=acc,
    provider_transaction_id=f"STEP62_TXN_3500_{acc.id}",
    defaults={
        "transaction_date": timezone.now().date(),
        "transaction_type": BankTransaction.TxnType.CREDIT,
        "amount": Decimal("3500.00"),
        "description": "IMPS CR-DIRECT CLIENT DEPOSIT UNALLOCATED",
        "reference_number": "IMPS998877",
    }
)
txn_25, _ = BankTransaction.objects.get_or_create(
    account=acc,
    provider_transaction_id=f"STEP62_TXN_25_{acc.id}",
    defaults={
        "transaction_date": timezone.now().date(),
        "transaction_type": BankTransaction.TxnType.DEBIT,
        "amount": Decimal("25.00"),
        "description": "BANK CHARGES SMS ALERT CHARGE",
        "reference_number": "CHG20261115",
    }
)
print(f"Created/Identified Transactions: Txn #{txn_3500.id} (₹{txn_3500.amount} CR), Txn #{txn_25.id} (₹{txn_25.amount} DR)")

# 2. Test BRS computation BEFORE resolution
brs_before = compute_bank_reconciliation_statement(admin_user, acc.id)
print("\n2. BANK RECONCILIATION STATEMENT (PRE-RESOLUTION):")
print(f"   Bank Statement Balance:    ₹{brs_before['bank_statement_balance']}")
print(f"   Cash Book Ledger Balance:  ₹{brs_before['cash_book_balance']}")
print(f"   Unreconciled Deposits:     ₹{brs_before['unreconciled_deposits']} ({brs_before['unreconciled_deposits_count']} txns)")
print(f"   Unreconciled Charges:      ₹{brs_before['unreconciled_charges']} ({brs_before['unreconciled_charges_count']} txns)")
print(f"   Adjusted Cash Book:        ₹{brs_before['adjusted_cash_book_balance']}")

# 3. Resolve ₹3,500 via Authorized Draft Invoice Allocation
print("\n3. RESOLVING ₹3,500 UNALLOCATED CREDIT:")
inv = create_draft_invoice_from_bank_transaction(admin_user, txn_3500.id)
txn_3500.refresh_from_db()
print(f"   Draft Invoice Created: #{inv.id} (Number: {inv.number}, Amount: ₹{inv.amount})")
print(f"   Txn #{txn_3500.id} Status: {txn_3500.reconciliation_status} | Notes: {txn_3500.reconciliation_notes}")
assert txn_3500.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED

# 4. Resolve ₹25 via Authorized Bank Charge Expense Posting
print("\n4. RESOLVING ₹25 BANK CHARGES DEBIT:")
exp = post_bank_charge_expense(admin_user, txn_25.id, "Bank Charges")
txn_25.refresh_from_db()
print(f"   Posted to Expense: #{exp.id} (Category: {exp.category.name}, Amount: ₹{exp.amount_paid})")
print(f"   Txn #{txn_25.id} Status: {txn_25.reconciliation_status} | Notes: {txn_25.reconciliation_notes}")
assert txn_25.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED

# 5. Clean up temporary pilot artifacts to preserve exact database baseline
order_to_del = inv.order
inv.delete()
order_to_del.delete()
exp.delete()
txn_3500.delete()
txn_25.delete()
print("\nPilot resolution test artifacts cleaned up safely.")

print("\n[ALL STEP 62 RECONCILIATION CLOSURE & BRS TESTS PASSED!]")

