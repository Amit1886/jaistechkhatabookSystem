import os, hashlib, datetime, sqlite3

files = [
    'media/bank_statements/consolidated_bank_transactions.csv',
    'media/bank_statements/consolidated_bank_transactions_DUMOFBW.csv',
    'media/bank_statements/consolidated_bank_transactions_TlWRE8R.csv'
]

print("=== 1. FILE HASHES, SIZES, AND TIMESTAMPS ===")
for p in files:
    if os.path.exists(p):
        with open(p, 'rb') as f:
            b = f.read()
            h = hashlib.sha256(b).hexdigest()
        mtime = datetime.datetime.fromtimestamp(os.path.getmtime(p))
        ctime = datetime.datetime.fromtimestamp(os.path.getctime(p))
        print(f"Path: {p}")
        print(f"  Size: {len(b)} bytes | SHA256: {h}")
        print(f"  Modified: {mtime} | Created: {ctime}")
    else:
        print(f"Path: {p} NOT FOUND")

print("\n=== 2. COMPLETE ROW CONTENTS OF THE FILES ===")
with open(files[0], 'r', encoding='utf-8') as f:
    lines = f.readlines()
    for idx, l in enumerate(lines):
        print(f"Row {idx+1}: {l.strip()}")

print("\n=== 3. DATABASE IMPORT LOGS ASSOCIATED WITH THESE FILES ===")
conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()
cur.execute('''
SELECT id, file, status, summary, error, created_at, owner_id
FROM bank_import_logs
WHERE file LIKE '%consolidated%';
''')
for r in cur.fetchall():
    print(dict(r))

print("\n=== 4. DESTINATION BANK ACCOUNT FOR BATCH #12 (BT #27) ===")
cur.execute('''
SELECT bt.id as bt_id, bt.account_id, ba.account_holder_name, ba.account_number_masked,
       cbank.name as bank_name, bt.provider_transaction_id, bt.reference_number,
       bt.description, bt.amount, bt.raw_payload
FROM bank_import_banktransaction bt
JOIN bank_import_bankaccount ba ON bt.account_id = ba.id
JOIN bank_import_bankconnection bc ON ba.connection_id = bc.id
JOIN bank_import_connectedbank cbank ON bc.bank_id = cbank.id
WHERE bt.id = 27;
''')
print(dict(cur.fetchone()))

conn.close()
