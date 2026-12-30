import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from bank_import.models import BankTransaction
from payments.models import PaymentTransaction, PaymentWebhookEventLog
from commerce.models import Payment, Invoice

txn = BankTransaction.objects.filter(reference_number="UPI20261115992").first()
if txn:
    print(f"BankTransaction ID: {txn.id}")
    print(f"Account: {txn.account.account_number_masked} (Bank: {txn.account.connection.bank.name})")
    print(f"Date: {txn.transaction_date}")
    print(f"Amount: {txn.amount} ({txn.transaction_type})")
    print(f"Reference / UTR: {txn.reference_number}")
    print(f"Narration: {txn.description}")
    print(f"Counterparty: {txn.counterparty_name} ({txn.counterparty_account})")
    print(f"Reconciliation Status: {txn.reconciliation_status}")
    print(f"Confidence: {txn.matching_confidence}")
    print(f"Notes: {txn.reconciliation_notes}")
    print(f"Matched Invoice: {txn.matched_invoice}")
    print(f"Matched Payment: {txn.matched_payment}")
    print(f"Matched Expense: {txn.matched_expense}")
    print(f"Matched Ledger Entry: {txn.matched_ledger_entry}")
    print(f"Raw Payload: {txn.raw_payload}")

print("\n--- Check Gateway Payment Transactions ---")
gw_txns = PaymentTransaction.objects.filter(external_ref__icontains="992")
print("Matching gateway transactions by ref:", list(gw_txns.values()))

gw_txns_amt = PaymentTransaction.objects.filter(amount=4500)
print("Matching gateway transactions by amount 4500:", list(gw_txns_amt.values()))

print("\n--- Check Webhook Event Logs ---")
wh_logs = PaymentWebhookEventLog.objects.filter(raw_body__icontains="992")
print("Matching webhook event logs count:", wh_logs.count())

print("\n--- Check Commerce Payments for 4500 ---")
comm_pays = Payment.objects.filter(amount=4500)
print("Matching Commerce Payments:", list(comm_pays.values()))

