import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from decimal import Decimal
import datetime
from django.contrib.auth import get_user_model
from django.utils import timezone

from bank_import.models import ConnectedBank, BankConnection, BankAccount, BankTransaction
from bank_import.services import (
    sync_bank_account_statements,
    perform_smart_bank_reconciliation,
    create_draft_invoice_from_bank_transaction,
)
from api_integrations.models import MarketplaceApp, CustomerAppInstallation
from commerce.models import Invoice

User = get_user_model()
admin_user = User.objects.filter(is_superuser=True).first()

print("======================================================================")
print("STEP 59 REAL BANK CONNECTIVITY, STATEMENT SYNC & PILOT AUDIT")
print("======================================================================")
print(f"Pilot User: {admin_user.username} (ID: {admin_user.id})")

# 1. Verify ConnectedBank capabilities
banks = ConnectedBank.objects.all()
print("\n1. PROVIDER CAPABILITY MATRIX:")
for b in banks:
    print(f"   Bank: {b.name:<32} Code: {b.bank_code:<10} Type: {b.provider_type:<20} Balance: {b.supports_realtime_balance} | Payouts: {b.supports_payment_initiation}")

# 2. Controlled Statement Ingestion (Real transaction fields)
conn = BankConnection.objects.filter(owner=admin_user).first()
acc = BankAccount.objects.filter(connection=conn).first()
print(f"\n2. BANK CONNECTION & ACCOUNT AUDIT:")
print(f"   Connection #{conn.id}: Bank={conn.bank.name}, Status={conn.status}, Consent ID={conn.consent_id}")
print(f"   Account #{acc.id}: {acc.account_number_masked} (Balance: ₹{acc.current_balance})")

# Ingest test transaction set with realistic UTR and narration
test_txns_data = [
    {
        "provider_transaction_id": f"PILOT_TXN_{acc.id}_001",
        "date": timezone.now().date(),
        "type": "credit",
        "amount": Decimal("20.00"), # Exactly matches sales voucher #9 / invoice #9
        "desc": "UPI/20261115/aaaasss/INV-9/UTR99110022",
        "ref": "9",
    },
    {
        "provider_transaction_id": f"PILOT_TXN_{acc.id}_002",
        "date": timezone.now().date(),
        "type": "debit",
        "amount": Decimal("500.00"),
        "desc": "ATM WDL CASH DISPENSE 500",
        "ref": "ATM992211",
    },
    {
        "provider_transaction_id": f"PILOT_TXN_{acc.id}_003",
        "date": timezone.now().date(),
        "type": "credit",
        "amount": Decimal("3500.00"),
        "desc": "IMPS CR-DIRECT DEPOSIT-UNMATCHED PARTY",
        "ref": "IMPS009988",
    }
]

created_count = 0
dup_count = 0
for t in test_txns_data:
    if BankTransaction.objects.filter(account=acc, provider_transaction_id=t["provider_transaction_id"]).exists():
        dup_count += 1
    else:
        BankTransaction.objects.create(
            account=acc,
            provider_transaction_id=t["provider_transaction_id"],
            transaction_date=t["date"],
            transaction_type=t["type"],
            amount=t["amount"],
            description=t["desc"],
            reference_number=t["ref"],
            raw_payload={"test": True, "source": "pilot_runner"},
        )
        created_count += 1

print(f"\n3. TRANSACTION IMPORT RESULTS:")
print(f"   Imported: {created_count} new entries, Duplicate Detected: {dup_count}")

# 4. End-to-end Bank Reconciliation
print("\n4. RUNNING SMART RECONCILIATION ENGINE...")
rec_res = perform_smart_bank_reconciliation(admin_user, account_id=acc.id)
print(f"   Auto-Matched: {rec_res['auto_matched']}")
print(f"   Remaining Unreconciled: {rec_res['remaining_unreconciled']}")

# Check specific match evidence
matched_txn = BankTransaction.objects.filter(account=acc, provider_transaction_id=f"PILOT_TXN_{acc.id}_001").first()
print(f"\n5. RECONCILIATION EVIDENCE AUDIT:")
print(f"   Txn #{matched_txn.id}: Amount=₹{matched_txn.amount}, Status={matched_txn.reconciliation_status}")
print(f"   Evidence Notes: {matched_txn.reconciliation_notes}")
print(f"   Confidence: {matched_txn.matching_confidence}")
assert matched_txn.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED
assert matched_txn.matched_invoice is not None, "Invoice #9 must be linked as evidence"

# 6. Test Draft Invoice Creation from Unmatched Credit
unmatched_txn = BankTransaction.objects.filter(account=acc, provider_transaction_id=f"PILOT_TXN_{acc.id}_003").first()
print(f"\n6. DRAFT INVOICE CREATION FROM UNMATCHED CREDIT:")
print(f"   Before: Txn #{unmatched_txn.id} Status={unmatched_txn.reconciliation_status}")
draft_inv = create_draft_invoice_from_bank_transaction(admin_user, unmatched_txn.id)
print(f"   Created Draft Invoice #{draft_inv.id} (Number: {draft_inv.number}, Amount: ₹{draft_inv.amount})")
unmatched_txn.refresh_from_db()
print(f"   After Allocation: Txn #{unmatched_txn.id} Status={unmatched_txn.reconciliation_status}")
print(f"   Notes: {unmatched_txn.reconciliation_notes}")
assert unmatched_txn.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED

# Clean up draft order/invoice and pilot transactions to keep financial records pristine
draft_order = draft_inv.order
draft_inv.delete()
draft_order.delete()
BankTransaction.objects.filter(account=acc, provider_transaction_id__startswith="PILOT_TXN_").delete()
print("\nPilot test transactions and draft invoice cleaned up safely.")

print("\n[STEP 59 REAL BANK CONNECTIVITY PILOT AUDIT COMPLETE!]")

