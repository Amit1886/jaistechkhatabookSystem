import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from bank_import.models import ConnectedBank, BankConnection, BankAccount

print("Existing ConnectedBank records:")
for b in ConnectedBank.objects.all():
    print(f"  ID: {b.id} | BankCode: {b.bank_code} | Name: {b.name} | ProviderType: {b.provider_type} | Active: {b.is_active}")

print(f"\nExisting BankConnection records: {BankConnection.objects.count()}")
for c in BankConnection.objects.all():
    print(f"  ID: {c.id} | Bank: {c.bank.name} | Owner: {c.owner.username} | Status: {c.status}")

print(f"\nExisting BankAccount records: {BankAccount.objects.count()}")
for a in BankAccount.objects.all():
    print(f"  ID: {a.id} | Name: {a.account_holder_name} | Masked: {a.account_number_masked} | Balance: ₹{a.current_balance}")
