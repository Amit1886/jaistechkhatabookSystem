import sqlite3

con = sqlite3.connect("db.sqlite3")
cur = con.cursor()

print("=== BANK TRANSACTION #24 ===")
cur.execute("SELECT * FROM bank_import_banktransaction WHERE id=24")
row = cur.fetchone()
cur.execute("PRAGMA table_info(bank_import_banktransaction)")
cols = [r[1] for r in cur.fetchall()]
for c, val in zip(cols, row):
    print(f"  {c}: {val}")

print("\n=== LEDGER TRANSACTION #405 ===")
cur.execute("SELECT * FROM ledger_ledgertransaction WHERE id=405")
row = cur.fetchone()
cur.execute("PRAGMA table_info(ledger_ledgertransaction)")
cols = [r[1] for r in cur.fetchall()]
for c, val in zip(cols, row):
    print(f"  {c}: {val}")

print("\n=== LEDGER ENTRIES FOR #405 ===")
cur.execute("SELECT * FROM ledger_ledgerentry WHERE transaction_id=405")
rows = cur.fetchall()
cur.execute("PRAGMA table_info(ledger_ledgerentry)")
cols = [r[1] for r in cur.fetchall()]
for r in rows:
    print(dict(zip(cols, r)))

print("\n=== RECONCILIATION MATCH RECORD FOR TXN #24 ===")
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%reconcil%'")
print("Reconciliation tables:", cur.fetchall())

con.close()
