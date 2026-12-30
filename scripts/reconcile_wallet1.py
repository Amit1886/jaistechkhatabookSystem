import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from wallet.models import Wallet, WalletTransaction
from django.db.models import Sum

w = Wallet.objects.get(id=1)
print(f"Wallet #1 (User: {w.user.username}):")
print(f"  Stored Balance (Decimal): {w.balance}")
print(f"  Stored Balance (Paise): {w.balance_paise}")

print("WalletTransaction fields:")
for f in WalletTransaction._meta.get_fields():
    print(f"  - {f.name}")

txs = WalletTransaction.objects.filter(wallet=w).order_by("-created_at")
print(f"\n  Total Transactions: {txs.count()}")
print("  Top 5 most recent transactions:")
for tx in txs[:5]:
    print(f"    TX #{tx.id} | {tx.created_at} | Entry: {tx.entry_type} | Amount: {tx.amount} (paise: {tx.amount_paise}) | After: {tx.balance_after_paise} paise | Desc: {tx.description}")

credits_paise = txs.filter(entry_type='credit').aggregate(s=Sum('amount_paise'))['s'] or 0
debits_paise = txs.filter(entry_type='debit').aggregate(s=Sum('amount_paise'))['s'] or 0
print(f"\nReconciliation:")
print(f"  Total Credits (paise): {credits_paise} (₹{credits_paise/100:.2f})")
print(f"  Total Debits (paise): {debits_paise} (₹{debits_paise/100:.2f})")
print(f"  Net Computed (paise): {credits_paise - debits_paise} (₹{(credits_paise - debits_paise)/100:.2f})")
print(f"  Stored Wallet balance_paise: {w.balance_paise} (₹{w.balance_paise/100:.2f})")
print(f"  Stored Wallet balance Decimal: {w.balance}")
