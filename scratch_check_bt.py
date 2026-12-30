import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from bank_import.models import BankTransaction, BankAccount
ba = BankAccount.objects.get(id=18)
print("BA 18 is_active:", ba.is_active)
ba_active = BankAccount.objects.filter(is_active=True).first()
print("Any active BA:", ba_active.id if ba_active else None)
ba_inactive = BankAccount.objects.filter(is_active=False).first()
print("Any inactive BA:", ba_inactive.id if ba_inactive else None)
