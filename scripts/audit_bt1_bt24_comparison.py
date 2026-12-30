import sqlite3

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print("=== DETAILED COMPARISON OF BT #1 (HDFC) AND BT #24 (KOTAK) ===")
cur.execute('''
SELECT bt.id, bt.account_id, ba.account_holder_name, ba.account_number_masked,
       cbank.name as bank_name, bc.owner_id as connection_owner_id,
       bt.provider_transaction_id, bt.transaction_date, bt.value_date,
       bt.transaction_type, bt.amount, bt.reference_number, bt.counterparty_name,
       bt.counterparty_account, bt.running_balance, bt.reconciliation_status,
       bt.matched_ledger_entry_id, bt.created_at, bt.reconciled_at
FROM bank_import_banktransaction bt
JOIN bank_import_bankaccount ba ON bt.account_id = ba.id
JOIN bank_import_bankconnection bc ON ba.connection_id = bc.id
JOIN bank_import_connectedbank cbank ON bc.bank_id = cbank.id
WHERE bt.id IN (1, 24);
''')
for r in cur.fetchall():
    print(dict(r))

conn.close()
