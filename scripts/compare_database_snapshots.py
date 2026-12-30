import os, sys
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

backup_path = BASE_DIR / "_appdata" / "backups" / "db_step73_4_prestart_20261115_201000.sqlite3"
current_path = BASE_DIR / "db.sqlite3"

conn_b = sqlite3.connect(backup_path)
conn_c = sqlite3.connect(current_path)
cur_b = conn_b.cursor()
cur_c = conn_c.cursor()

# Get all table names
cur_b.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
tables = [row[0] for row in cur_b.fetchall()]

print(f"{'TABLE NAME':<45} | {'BEFORE':<8} | {'NOW':<8} | {'DIFF':<6}")
print("-" * 75)
changed_tables = []
for t in sorted(tables):
    try:
        cur_b.execute(f"SELECT COUNT(*) FROM {t}")
        cnt_b = cur_b.fetchone()[0]
        cur_c.execute(f"SELECT COUNT(*) FROM {t}")
        cnt_c = cur_c.fetchone()[0]
        diff = cnt_c - cnt_b
        if diff != 0 or t in ['ledger_ledgerentry', 'ledger_ledgertransaction', 'khataapp_transaction', 'bank_import_banktransaction', 'bank_import_logs']:
            print(f"{t:<45} | {cnt_b:<8} | {cnt_c:<8} | {diff:+<6}")
            changed_tables.append((t, cnt_b, cnt_c, diff))
    except Exception as e:
        pass

print("\n--- DETAILED SUMMARY OF CHANGED ROWS ---")
for t, cnt_b, cnt_c, diff in changed_tables:
    if diff > 0:
        cur_b.execute(f"SELECT id FROM {t}")
        ids_b = set(r[0] for r in cur_b.fetchall())
        cur_c.execute(f"SELECT id FROM {t}")
        ids_c = set(r[0] for r in cur_c.fetchall())
        new_ids = ids_c - ids_b
        print(f"Table '{t}': +{len(new_ids)} new rows with IDs: {sorted(list(new_ids))}")

conn_b.close()
conn_c.close()
