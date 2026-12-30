import sqlite3, json

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print('=== 1. BANK TRANSACTIONS BT #1 and BT #24 ===')
cur.execute('SELECT * FROM bank_import_banktransaction WHERE id IN (1, 24);')
for r in cur.fetchall():
    d = dict(r)
    # decode raw_payload if json string
    print(f"ID: {d['id']} | Account: {d['account_id']} | Type: {d['transaction_type']} | Amount: {d['amount']} | Date: {d['transaction_date']} | Status: {d['reconciliation_status']}")
    print(f"  Description: {d['description']}")
    print(f"  Reference: {d['reference_number']} | Provider ID: {d['provider_transaction_id']}")
    print(f"  Matched Entry: {d['matched_ledger_entry_id']} | Invoice: {d['matched_invoice_id']} | Payment: {d['matched_payment_id']} | Expense: {d['matched_expense_id']}")
    print(f"  Raw Payload: {d['raw_payload']}")
    print(f"  Created At: {d['created_at']} | Reconciled At: {d['reconciled_at']}")

print('\n=== 2. BANK ACCOUNTS FOR BT1 / BT24 ===')
cur.execute('''
SELECT b.id, b.account_holder_name, b.account_number_masked, b.ledger_account_id, c.bank_id, kb.name as bank_name 
FROM bank_import_bankaccount b 
LEFT JOIN bank_import_bankconnection c ON b.connection_id = c.id 
LEFT JOIN bank_import_connectedbank kb ON c.bank_id = kb.id 
WHERE b.id IN (1, 5);
''')
for r in cur.fetchall():
    print(dict(r))

print('\n=== 3. VOUCHERS 405 AND 406 (ledger_ledgertransaction) ===')
cur.execute('SELECT * FROM ledger_ledgertransaction WHERE id IN (405, 406);')
for r in cur.fetchall():
    print(dict(r))

print('\n=== 4. ENTRIES FOR VOUCHER 405 AND 406 ===')
cur.execute('''
SELECT e.id, e.transaction_id, e.account_id, a.code, a.name, e.debit, e.credit, e.description, e.line_no, e.created_at 
FROM ledger_ledgerentry e 
JOIN ledger_ledgeraccount a ON e.account_id = a.id 
WHERE e.transaction_id IN (405, 406) 
ORDER BY e.transaction_id, e.line_no;
''')
for r in cur.fetchall():
    print(dict(r))

print('\n=== 5. CHECK AUDIT LOGS OR RECONCILIATION TICKETS ===')
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE '%audit%' OR name LIKE '%ticket%' OR name LIKE '%reconciliation%' OR name LIKE '%correction%');")
tables = [row[0] for row in cur.fetchall()]
print('Relevant tables:', tables)

for t in tables:
    try:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        cnt = cur.fetchone()[0]
        print(f"Table {t}: {cnt} rows")
        # search for 405 or 406 or BT24 or CORR-BT24
        cur.execute(f"PRAGMA table_info({t});")
        cols = [c[1] for c in cur.fetchall()]
        cur.execute(f"SELECT * FROM {t} LIMIT 5;")
        sample = cur.fetchall()
        for s in sample:
            s_str = str(dict(s))
            if any(term in s_str for term in ['405', '406', 'BT24', 'BT1', 'CORR']):
                print(f"  Match in {t}: {s_str}")
    except Exception as e:
        pass

conn.close()
