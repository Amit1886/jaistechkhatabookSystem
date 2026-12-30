import os, sys
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from ledger.models import LedgerEntry, LedgerTransaction, LedgerAccount
from khataapp.models import Transaction as KhataTransaction, Party

backup_path = BASE_DIR / "_appdata" / "backups" / "db_step73_4_prestart_20261115_201000.sqlite3"
current_path = BASE_DIR / "db.sqlite3"

print("--- COMPARING SQLITE TABLES DIRECTLY ---")
conn_b = sqlite3.connect(backup_path)
conn_c = sqlite3.connect(current_path)

cur_b = conn_b.cursor()
cur_c = conn_c.cursor()

# 1. Compare LedgerEntry
cur_b.execute("SELECT id, transaction_id, account_id, debit, credit FROM ledger_ledgerentry")
entries_b = {row[0]: row for row in cur_b.fetchall()}

cur_c.execute("SELECT id, transaction_id, account_id, debit, credit FROM ledger_ledgerentry")
entries_c = {row[0]: row for row in cur_c.fetchall()}

new_entry_ids = sorted(list(set(entries_c.keys()) - set(entries_b.keys())))
deleted_entry_ids = set(entries_b.keys()) - set(entries_c.keys())

print(f"LedgerEntry count before: {len(entries_b)}, now: {len(entries_c)}")
print(f"New LedgerEntry IDs: {new_entry_ids}")
print(f"Deleted LedgerEntry IDs: {deleted_entry_ids}")

for nid in new_entry_ids:
    row = entries_c[nid]
    le = LedgerEntry.objects.filter(id=nid).select_related("transaction", "account").first()
    if le:
        txn = le.transaction
        print(f"New LedgerEntry ID {nid}: TxnID={txn.id}, Date={txn.date}, Dr={le.debit}, Cr={le.credit}, Acc={le.account.code} ({le.account.name}), TxnType={getattr(txn, 'transaction_type', '')}, Narration={getattr(txn, 'narration', getattr(txn, 'notes', ''))}")

# 2. Check if LedgerTransactions changed
cur_b.execute("SELECT id, date, total_amount FROM ledger_ledgertransaction")
txns_b = {row[0]: row for row in cur_b.fetchall()}

cur_c.execute("SELECT id, date, total_amount FROM ledger_ledgertransaction")
txns_c = {row[0]: row for row in cur_c.fetchall()}

new_txn_ids = sorted(list(set(txns_c.keys()) - set(txns_b.keys())))
print(f"\nLedgerTransaction count before: {len(txns_b)}, now: {len(txns_c)}")
print(f"New LedgerTransaction IDs: {new_txn_ids}")
for ntid in new_txn_ids:
    lt = LedgerTransaction.objects.filter(id=ntid).first()
    print(f"New LedgerTransaction ID {ntid}: date={lt.date}, amount={lt.total_amount}, vtype={getattr(lt, 'voucher_type', '')}, ref={getattr(lt, 'reference', '')}")

# 3. Check Khataapp Transaction table
cur_b.execute("SELECT id, txn_type, amount, date, notes, voucher_type FROM khataapp_transaction")
khata_b = {row[0]: row for row in cur_b.fetchall()}

cur_c.execute("SELECT id, txn_type, amount, date, notes, voucher_type FROM khataapp_transaction")
khata_c = {row[0]: row for row in cur_c.fetchall()}

new_khata_ids = sorted(list(set(khata_c.keys()) - set(khata_b.keys())))
print(f"\nKhataTransaction count before: {len(khata_b)}, now: {len(khata_c)}")
print(f"New KhataTransaction IDs: {new_khata_ids}")
for kid in new_khata_ids:
    row = khata_c[kid]
    print(f"New KhataTransaction ID {kid}: type={row[1]}, amt={row[2]}, date={row[3]}, notes='{row[4]}', vtype='{row[5]}'")

conn_b.close()
conn_c.close()
