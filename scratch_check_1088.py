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

for b in BankAccount.objects.filter(account_number_masked="XXXXXX1088"):
    print(f"BA #{b.id}: Bank={b.connection.bank.bank_code} ({b.connection.bank.name}) | Holder={b.account_holder_name} | Hash={b.account_number_hash} | IFSC={b.ifsc_code} | Active={b.is_active} | Conn={b.connection_id}")
