import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from bank_import.models import BankAccount, BankConnection, BankTransaction, BankImportLog, BankAccountOpeningBalance

print("=== BANK ACCOUNTS ===")
for ba in BankAccount.objects.all():
    print(f"ID: {ba.id}, Holder: {ba.account_holder_name}, Masked: {ba.account_number_masked}, Bank: {ba.connection.bank.name}, BankCode: {ba.connection.bank.bank_code}, Balance: {ba.current_balance}, Opening: {ba.opening_balance}")

print("\n=== RECENT TRANSACTIONS ===")
for t in BankTransaction.objects.all():
    print(f"ID: {t.id}, AccID: {t.account_id}, Date: {t.transaction_date}, Amt: {t.amount}, Type: {t.transaction_type}, Status: {t.reconciliation_status}, Ref: {t.reference_number}")

print("\n=== RECENT IMPORT LOGS ===")
for l in BankImportLog.objects.all()[:5]:
    print(f"ID: {l.id}, Status: {l.status}, Created: {l.created_at}, Summary: {l.summary}")

print("\n=== OPENING BALANCES ===")
for ob in BankAccountOpeningBalance.objects.all():
    print(f"ID: {ob.id}, Account: {ob.account.account_number_masked}, Ref: {ob.reference_number}, Amt: {ob.opening_balance}, Status: {ob.verification_status}")
