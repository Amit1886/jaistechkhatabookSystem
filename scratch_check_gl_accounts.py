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

for ba in BankAccount.objects.all():
    print(f"BankAccount #{ba.id} ({ba.connection.bank.bank_code}): mapped_gl={ba.ledger_account_id}")

for la in LedgerAccount.objects.filter(code__in=["1010-HDFC", "1020-KOTAK", "1090-IDFC-1088", "1090-BOB-1088", "1090-INDB-9999", "1090-DEMO_BANK-9999"]):
    print(f"LedgerAccount #{la.id}: code={la.code}, name={la.name}, owner={la.owner.username}")
