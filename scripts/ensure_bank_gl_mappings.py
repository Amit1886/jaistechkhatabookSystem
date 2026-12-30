import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from bank_import.models import BankAccount
from ledger.models import LedgerAccount
from django.contrib.auth import get_user_model

User = get_user_model()
shadab = User.objects.get(username="Shadab")

mappings = [
    (1, "1010-HDFC", "HDFC Bank - XXXXXX9821"),
    (5, "1020-KOTAK", "Kotak Mahindra Bank - XXXXXX1088"),
    (6, "1090-IDFC-1088", "IDFC FIRST Bank - XXXXXX1088"),
    (17, "1090-BOB-1088", "Bank of Baroda - XXXXXX1088"),
    (18, "1090-INDB-9999", "Indian Bank - DEMO-XXXX9999"),
    (4, "1090-DEMO_BANK-9999", "Demo Commercial Bank - DEMO-XXXX9999"),
]

for ba_id, code, name in mappings:
    ba = BankAccount.objects.get(id=ba_id)
    la, created = LedgerAccount.objects.get_or_create(
        owner=shadab,
        code=code,
        defaults={
            "name": name,
            "account_type": LedgerAccount.AccountType.ASSET,
            "is_system": False,
        }
    )
    if ba.ledger_account != la:
        ba.ledger_account = la
        ba.save(update_fields=["ledger_account"])
        print(f"Mapped BA #{ba.id} ({ba.connection.bank.bank_code}) -> GL #{la.id} ({la.code})")
    else:
        print(f"BA #{ba.id} already mapped -> GL #{la.id} ({la.code})")
