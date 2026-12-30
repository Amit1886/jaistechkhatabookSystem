import os
import sys
import django

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from ledger.models import LedgerTransaction

lt = LedgerTransaction.objects.get(id=405)
print("=== LT #405 ===")
for k, v in lt.__dict__.items():
    if not k.startswith('_'):
        print(f"  {k}: {v}")

print("\n=== ENTRIES IN LT #405 ===")
for e in lt.entries.all():
    print(f"  Entry #{e.id}: Account ID={e.account_id}, Code='{e.account.code}', Name='{e.account.name}', Type='{e.account.account_type}', Dr={e.debit}, Cr={e.credit}, Party={e.party}, Desc='{e.description}'")
