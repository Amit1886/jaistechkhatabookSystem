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
from ledger.models import LedgerTransaction, LedgerEntry, LedgerAccount

bt = BankTransaction.objects.get(id=24)
print(f"BankTransaction #24: amount={bt.amount}, type={bt.transaction_type}, desc={bt.description}, account_id={bt.account_id}")
acc = bt.account
print(f"BankAccount #{acc.id}: {acc.account_number_masked}, ledger_account_id={acc.ledger_account_id}, ledger_account={acc.ledger_account}")

lt = LedgerTransaction.objects.filter(id=405).first()
print(f"LedgerTransaction #405: id={lt.id if lt else None}, ref_type={lt.reference_type if lt else None}, ref_id={lt.reference_id if lt else None}, date={lt.date if lt else None}")
if lt:
    for e in lt.entries.all():
        print(f"  Entry #{e.id}: account_id={e.account_id}, code={e.account.code}, name={e.account.name}, debit={e.debit}, credit={e.credit}")

acc_174 = LedgerAccount.objects.filter(id=174).first()
print(f"Account #174: {acc_174.id if acc_174 else None}, code={acc_174.code if acc_174 else None}, name={acc_174.name if acc_174 else None}")
acc_5 = LedgerAccount.objects.filter(id=5).first()
print(f"Account #5: {acc_5.id if acc_5 else None}, code={acc_5.code if acc_5 else None}, name={acc_5.name if acc_5 else None}")
