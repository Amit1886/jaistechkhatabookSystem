import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from bank_import.models import ConnectedBank, BankConnection, BankAccount, BankTransaction

print("--- CONNECTED BANKS ---")
for b in ConnectedBank.objects.all():
    print(f"ID={b.id}, Name={b.name}, Code={b.bank_code}, Provider={b.provider_type}")

print("\n--- BANK CONNECTIONS ---")
for c in BankConnection.objects.all():
    print(f"ID={c.id}, Bank={c.bank.name} ({c.bank.bank_code}), Owner={c.owner.username}, Status={c.status}")

print("\n--- BANK ACCOUNTS ---")
for a in BankAccount.objects.all():
    print(f"ID={a.id}, Masked={a.account_number_masked}, Holder={a.account_holder_name}, Balance={a.current_balance}, Bank={a.connection.bank.bank_code}")

print("\n--- BANK TRANSACTIONS ---")
for t in BankTransaction.objects.all():
    print(f"ID={t.id}, Date={t.transaction_date}, Amount={t.amount}, Type={t.transaction_type}, Status={t.reconciliation_status}, Ref={t.reference_number}")
