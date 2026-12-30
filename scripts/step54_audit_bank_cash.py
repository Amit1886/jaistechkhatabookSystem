import os, sys
from decimal import Decimal
sys.path.insert(0, r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from commerce.models import Invoice, Payment
from ledger.models import LedgerAccount, LedgerEntry
from accounts.models import User
from django.db.models import Sum

print("=== VERIFYING BANK ACCOUNTS & RECONCILIATIONS ===")
bank_accs = LedgerAccount.objects.filter(code='BANK')
print(f"Total Bank Accounts found: {bank_accs.count()}")

for b in bank_accs:
    owner = b.owner.username if b.owner else "None"
    dr = LedgerEntry.objects.filter(account=b).aggregate(Sum('debit'))['debit__sum'] or Decimal("0.00")
    cr = LedgerEntry.objects.filter(account=b).aggregate(Sum('credit'))['credit__sum'] or Decimal("0.00")
    bal = dr - cr
    tx_count = LedgerEntry.objects.filter(account=b).count()
    print(f"  Account ID {b.id}: {b.name:<15} (Owner: {owner:<18}) | Entries: {tx_count:<3} | Dr: {dr:<10} | Cr: {cr:<10} | Bal: {bal}")

print("\n=== VERIFYING CASH ACCOUNTS ===")
cash_accs = LedgerAccount.objects.filter(code='CASH')
for c in cash_accs:
    owner = c.owner.username if c.owner else "None"
    dr = LedgerEntry.objects.filter(account=c).aggregate(Sum('debit'))['debit__sum'] or Decimal("0.00")
    cr = LedgerEntry.objects.filter(account=c).aggregate(Sum('credit'))['credit__sum'] or Decimal("0.00")
    bal = dr - cr
    tx_count = LedgerEntry.objects.filter(account=c).count()
    print(f"  Account ID {c.id}: {c.name:<15} (Owner: {owner:<18}) | Entries: {tx_count:<3} | Dr: {dr:<10} | Cr: {cr:<10} | Bal: {bal}")

