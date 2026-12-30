import os, sys
sys.path.insert(0, '.')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()

from django.conf import settings
print('=== DATABASES CONFIGURED ===')
for alias, cfg in settings.DATABASES.items():
    print('  alias:', alias, 'engine:', cfg.get('ENGINE'), 'name:', cfg.get('NAME'))

import sqlite3
db_path = str(settings.DATABASES['default']['NAME'])
print('\n=== ACTIVE DB FILE AUDIT ===')
print('Active default DB path:', db_path)
print('File exists:', os.path.exists(db_path))
if os.path.exists(db_path):
    print('File Size (bytes):', os.path.getsize(db_path))

con = sqlite3.connect(db_path)
cur = con.cursor()
cur.execute('PRAGMA integrity_check;')
print('PRAGMA integrity_check:', cur.fetchall())

from bank_import.models import BankTransaction
from ledger.models import LedgerEntry, LedgerTransaction

print('\n=== FINANCIAL ROW-LEVEL INVARIANTS ===')
for btid in [1, 24, 27]:
    bt = BankTransaction.objects.filter(id=btid).first()
    print('BT #' + str(btid) + ': Amount=' + str(getattr(bt, 'amount', None)) + ', Status=' + str(getattr(bt, 'reconciliation_status', None)))

for tid in [405, 406]:
    t = LedgerTransaction.objects.filter(id=tid).first()
    print('LedgerTransaction #' + str(tid) + ': VoucherType=' + str(getattr(t, 'voucher_type', None)) + ', Total=' + str(getattr(t, 'total_amount', None)))

for eid in [1031, 1032, 1033, 1034]:
    e = LedgerEntry.objects.filter(id=eid).first()
    print('LedgerEntry #' + str(eid) + ': Txn=' + str(getattr(e, 'transaction_id', None)) + ', Dr=' + str(getattr(e, 'debit', None)) + ', Cr=' + str(getattr(e, 'credit', None)))

# Check wallet tables and transaction count
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%wallet%';")
wallet_tables = [r[0] for r in cur.fetchall()]
print('\n=== WALLET AUDIT ===')
print('Wallet tables:', wallet_tables)
for wt in wallet_tables:
    try:
        cur.execute(f"SELECT COUNT(*) FROM {wt};")
        print(f"  {wt} count: {cur.fetchone()[0]}")
    except Exception as ex:
        print(f"  {wt} error: {ex}")

# Check realtime and event tables
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE '%realtime%' OR name LIKE '%event%' OR name LIKE '%broadcast%');")
event_tables = [r[0] for r in cur.fetchall()]
print('\n=== REALTIME & EVENT AUDIT ===')
print('Realtime tables:', event_tables)
for et in event_tables:
    try:
        cur.execute(f"SELECT COUNT(*) FROM {et};")
        print(f"  {et} count: {cur.fetchone()[0]}")
    except Exception as ex:
        print(f"  {et} error: {ex}")

con.close()
