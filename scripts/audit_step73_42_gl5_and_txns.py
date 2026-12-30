import sqlite3

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print("=== 1. ALL ENTRIES POSTED TO GL #5 (BANK) ===")
cur.execute('''
SELECT e.id, e.transaction_id, t.voucher_type, t.reference_type, t.reference_id, t.reference_no, t.date, 
       e.debit, e.credit, e.description, e.line_no, e.created_at
FROM ledger_ledgerentry e
JOIN ledger_ledgertransaction t ON e.transaction_id = t.id
WHERE e.account_id = 5
ORDER BY e.id;
''')
gl5_entries = cur.fetchall()
total_dr = 0
total_cr = 0
for r in gl5_entries:
    d = dict(r)
    total_dr += d['debit']
    total_cr += d['credit']
    print(f"Entry #{d['id']} | Txn #{d['transaction_id']} ({d['voucher_type']}) | Ref: {d['reference_type']} #{d['reference_id']} | Date: {d['date']} | Dr: {d['debit']} | Cr: {d['credit']} | Desc: {d['description']}")

print(f"\nGL #5 Total Debit: {total_dr} | Total Credit: {total_cr} | Net Dr: {total_dr - total_cr}")

print("\n=== 2. BANK TRANSACTIONS SUMMARY PER ACCOUNT ===")
cur.execute('''
SELECT a.id, a.account_holder_name, a.account_number_masked, kb.name as bank_name, a.ledger_account_id, la.code as gl_code,
       COUNT(bt.id) as txn_count,
       SUM(CASE WHEN bt.transaction_type = 'credit' THEN bt.amount ELSE 0 END) as total_credits,
       SUM(CASE WHEN bt.transaction_type = 'debit' THEN bt.amount ELSE 0 END) as total_debits
FROM bank_import_bankaccount a
LEFT JOIN bank_import_bankconnection c ON a.connection_id = c.id
LEFT JOIN bank_import_connectedbank kb ON c.bank_id = kb.id
LEFT JOIN ledger_ledgeraccount la ON a.ledger_account_id = la.id
LEFT JOIN bank_import_banktransaction bt ON bt.account_id = a.id
GROUP BY a.id;
''')
for r in cur.fetchall():
    print(dict(r))

print("\n=== 3. ALL BANK TRANSACTIONS IN HDFC (Account 1) ===")
cur.execute('''
SELECT id, transaction_date, transaction_type, amount, description, reference_number, reconciliation_status, matched_ledger_entry_id
FROM bank_import_banktransaction
WHERE account_id = 1;
''')
for r in cur.fetchall():
    print(dict(r))

print("\n=== 4. ALL BANK TRANSACTIONS IN KOTAK (Account 5) ===")
cur.execute('''
SELECT id, transaction_date, transaction_type, amount, description, reference_number, reconciliation_status, matched_ledger_entry_id
FROM bank_import_banktransaction
WHERE account_id = 5;
''')
for r in cur.fetchall():
    print(dict(r))

print("\n=== 5. ALL BANK TRANSACTIONS IN INDIAN BANK (Account 18) ===")
cur.execute('''
SELECT id, transaction_date, transaction_type, amount, description, reference_number, reconciliation_status, matched_ledger_entry_id
FROM bank_import_banktransaction
WHERE account_id = 18;
''')
for r in cur.fetchall():
    print(dict(r))

conn.close()
