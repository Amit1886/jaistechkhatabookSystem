import os, sys
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from ledger.models import LedgerTransaction, LedgerEntry
from bank_import.models import BankTransaction
from khataapp.models import Transaction as KhataTransaction

print("=== CHECKING ACTIVE DB (db.sqlite3) FOR VOUCHER #404 AND BT #25 ===")
lt404 = LedgerTransaction.objects.filter(id=404).first()
print(f"LedgerTransaction #404 in active DB: {lt404}")
if lt404:
    print(f"  Voucher Type: {lt404.voucher_type}, Date: {lt404.date}, Ref: {lt404.reference_type} #{lt404.reference_id}")
    for e in lt404.entries.all():
        print(f"    Line {e.line_no}: Acc {e.account.code} | Dr {e.debit} | Cr {e.credit}")

le404 = LedgerEntry.objects.filter(transaction_id=404)
print(f"LedgerEntries with transaction_id=404: {list(le404)}")

bt25 = BankTransaction.objects.filter(id=25).first()
print(f"BankTransaction #25 in active DB: {bt25}")

# Check step 73.6 backup
b736 = BASE_DIR / "_appdata" / "backups" / "db_step73_6_prestart_20261115_204100.sqlite3"
conn_b = sqlite3.connect(b736)
cur_b = conn_b.cursor()
cur_b.execute("SELECT COUNT(*) FROM ledger_ledgertransaction WHERE id=404")
print(f"LedgerTransaction #404 in Step 73.6 backup count: {cur_b.fetchone()[0]}")
cur_b.execute("SELECT COUNT(*) FROM bank_import_banktransaction WHERE id=25")
print(f"BankTransaction #25 in Step 73.6 backup count: {cur_b.fetchone()[0]}")
conn_b.close()

# Check SQLite sequence in active DB
conn_act = sqlite3.connect(BASE_DIR / "db.sqlite3")
cur_act = conn_act.cursor()
cur_act.execute("SELECT seq FROM sqlite_sequence WHERE name='ledger_ledgertransaction'")
print(f"sqlite_sequence for ledger_ledgertransaction: {cur_act.fetchone()}")
cur_act.execute("SELECT seq FROM sqlite_sequence WHERE name='ledger_ledgerentry'")
print(f"sqlite_sequence for ledger_ledgerentry: {cur_act.fetchone()}")
cur_act.execute("SELECT seq FROM sqlite_sequence WHERE name='bank_import_banktransaction'")
print(f"sqlite_sequence for bank_import_banktransaction: {cur_act.fetchone()}")
conn_act.close()
