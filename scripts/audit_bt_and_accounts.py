import sqlite3, json

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print("=== BANK ACCOUNTS 1, 5, 18 ===")
cur.execute("SELECT * FROM bank_import_bankaccount WHERE id IN (1, 5, 18);")
for r in cur.fetchall():
    print(dict(r))

print("\n=== BANK TRANSACTIONS 1, 24, 27 ===")
cur.execute("SELECT id, provider_transaction_id, transaction_date, amount, transaction_type, running_balance, description, reference_number, reconciliation_status, account_id, matched_ledger_entry_id, raw_payload FROM bank_import_banktransaction WHERE id IN (1, 24, 27);")
for r in cur.fetchall():
    d = dict(r)
    # print raw payload summarized
    if d.get('raw_payload'):
        try:
            pl = json.loads(d['raw_payload'])
            d['raw_payload_keys'] = list(pl.keys())
            del d['raw_payload']
        except:
            pass
    print(d)

print("\n=== BANK IMPORT LOGS (RECENT 10) ===")
cur.execute("SELECT * FROM bank_import_logs ORDER BY id DESC LIMIT 10;")
for r in cur.fetchall():
    print(dict(r))
