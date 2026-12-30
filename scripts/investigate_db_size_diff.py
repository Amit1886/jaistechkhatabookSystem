import sqlite3, os

db43 = '_appdata/backups/db_step73_43_prestart_20261123_182452.sqlite3'
db44 = '_appdata/backups/db_step73_44_prestart_20261123_183706.sqlite3'
db45 = 'db.sqlite3'

print("=== 1. FILE SIZES ===")
print("Step 73.43 DB size:", os.path.getsize(db43))
print("Step 73.44 DB size:", os.path.getsize(db44))
print("Current DB size:    ", os.path.getsize(db45))
diff = os.path.getsize(db44) - os.path.getsize(db43)
print(f"Size difference: {diff} bytes (Exactly {diff // 4096} SQLite page(s) of 4096 bytes)")

print("\n=== 2. PRAGMA PAGE INFO ===")
for path, label in [(db43, 'Step 73.43'), (db44, 'Step 73.44'), (db45, 'Current')]:
    conn = sqlite3.connect(path)
    cur = conn.cursor()
    cur.execute("PRAGMA page_size;")
    ps = cur.fetchone()[0]
    cur.execute("PRAGMA page_count;")
    pc = cur.fetchone()[0]
    cur.execute("PRAGMA freelist_count;")
    fc = cur.fetchone()[0]
    cur.execute("PRAGMA user_version;")
    uv = cur.fetchone()[0]
    conn.close()
    print(f"{label:<12}: page_size={ps}, page_count={pc}, freelist_count={fc}, user_version={uv}")

print("\n=== 3. COMPARE TABLE ROW COUNTS ACROSS DB43 AND DB44 ===")
conn43 = sqlite3.connect(db43)
cur43 = conn43.cursor()
conn44 = sqlite3.connect(db44)
cur44 = conn44.cursor()

cur43.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
tables = [r[0] for r in cur43.fetchall() if not r[0].startswith('sqlite_')]

changed_tables = []
for t in tables:
    try:
        cur43.execute(f"SELECT COUNT(*) FROM {t};")
        c43 = cur43.fetchone()[0]
        cur44.execute(f"SELECT COUNT(*) FROM {t};")
        c44 = cur44.fetchone()[0]
        if c43 != c44:
            changed_tables.append((t, c43, c44))
    except Exception as e:
        pass

conn43.close()
conn44.close()

if changed_tables:
    print(f"Tables with changed row counts: {changed_tables}")
else:
    print("ALL TABLE ROW COUNTS ARE 100% IDENTICAL ACROSS DB43 AND DB44!")

print("\n=== 4. CHECK FINANCIAL INVARIANTS IN CURRENT DB ===")
conn = sqlite3.connect(db45)
cur = conn.cursor()
# Vouchers 405, 406
cur.execute("SELECT id, total_debit, total_credit, reference_type, reference_id FROM ledger_ledgertransaction WHERE id IN (405, 406);")
for r in cur.fetchall():
    print("Voucher:", r)
# Entries 1031 to 1034
cur.execute("SELECT id, transaction_id, account_id, debit, credit FROM ledger_ledgerentry WHERE id IN (1031, 1032, 1033, 1034);")
for r in cur.fetchall():
    print("Entry:", r)
# Bank Transactions 1, 24, 27
cur.execute("SELECT id, account_id, amount, transaction_type, reconciliation_status, matched_ledger_entry_id FROM bank_import_banktransaction WHERE id IN (1, 24, 27);")
for r in cur.fetchall():
    print("BT:", r)
# GL Accounts 4, 5, 174
cur.execute('''
SELECT a.id, a.code, SUM(e.debit) as dr, SUM(e.credit) as cr
FROM ledger_ledgeraccount a
LEFT JOIN ledger_ledgerentry e ON a.id = e.account_id
WHERE a.id IN (4, 5, 174)
GROUP BY a.id, a.code;
''')
for r in cur.fetchall():
    print("GL Account:", r)

conn.close()
