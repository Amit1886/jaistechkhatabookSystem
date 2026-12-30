import sys, os
from pathlib import Path

BASE_DIR = Path('jaistechkhatabookSystem').resolve()
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from wallet.models import Wallet, WalletTransaction
from django.contrib.auth import get_user_model

User = get_user_model()
shadab = User.objects.get(id=1)
w = Wallet.objects.get(user=shadab)

print(f"Wallet #{w.id} for user {shadab.username}:")
print(f"  balance_paise: {w.balance_paise} (Rs. {w.balance_paise / 100:.2f})")
print(f"  balance_rupees: {w.balance_rupees}")

txs = WalletTransaction.objects.filter(wallet=w).order_by('id')
print(f"Total transactions for this wallet: {txs.count()}")

total_credits = 0
total_debits = 0

for t in txs:
    amt = t.amount_paise / 100
    bal_after = (t.balance_after_paise or 0) / 100
    svc = getattr(t, 'service', '-') or '-'
    desc = (getattr(t, 'description', '') or '')[:30]
    print(f"ID={t.id:4} | Date={t.created_at} | Type={t.entry_type:6} | Svc={svc:12} | Amt=Rs.{amt:8.2f} | BalAfter=Rs.{bal_after:8.2f} | {desc}")
    if t.entry_type.upper() in ['CREDIT', 'TOPUP', 'INFLOW']:
        total_credits += t.amount_paise
    elif t.entry_type.upper() in ['DEBIT', 'OUTFLOW', 'CHARGE']:
        total_debits += t.amount_paise
    else:
        print(f"  UNKNOWN TYPE: {t.entry_type}")

print(f"Sum Credits: Rs. {total_credits/100:.2f}")
print(f"Sum Debits:  Rs. {total_debits/100:.2f}")
print(f"Credits - Debits = Rs. {(total_credits - total_debits)/100:.2f}")
print(f"Actual Wallet balance: Rs. {w.balance_paise/100:.2f}")
diff = (w.balance_paise - (total_credits - total_debits)) / 100
print(f"Difference: Rs. {diff:.2f}")

# Check all fields of Wallet
print("\nWallet fields:")
for f in Wallet._meta.fields:
    print(f"  {f.name}: {getattr(w, f.name)}")
