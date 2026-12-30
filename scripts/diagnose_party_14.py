import os, sys, django
sys.path.insert(0, os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()

from khataapp.models import Party, Transaction
from django.contrib.auth import get_user_model

p14 = Party.objects.filter(id=14).first()
if p14:
    print(f"Party 14: id={p14.id}, name={p14.name}, owner={p14.owner_id} ({p14.owner.username}), party_type={p14.party_type}, opening_balance={p14.opening_balance}, balance_type={p14.balance_type}")
    txns = Transaction.objects.filter(party=p14)
    print(f"Total transactions for Party 14: {txns.count()}")
    for t in txns:
        print(f"  Txn {t.id}: date={t.date}, type={t.txn_type}, mode={t.txn_mode}, amount={t.amount}, notes={t.notes}")
else:
    print("Party 14 NOT found!")
    print("Available parties:")
    for p in Party.objects.all()[:15]:
        cnt = Transaction.objects.filter(party=p).count()
        print(f"  Party {p.id}: {p.name} (owner: {p.owner.username}, txns: {cnt})")

