import sqlite3, json

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print("=== 1. SEARCH COMMERCE_INVOICE AMOUNT = 4500 ===")
cur.execute("SELECT * FROM commerce_invoice WHERE amount = 4500 OR amount = 4500.00;")
invoices = cur.fetchall()
print(f"Matching Invoices: {len(invoices)}")
for inv in invoices:
    print(dict(inv))

print("\n=== 2. SEARCH COMMERCE_PAYMENT AMOUNT = 4500 ===")
cur.execute("SELECT * FROM commerce_payment WHERE amount = 4500 OR amount = 4500.00;")
payments = cur.fetchall()
print(f"Matching Payments: {len(payments)}")
for p in payments:
    print(dict(p))

print("\n=== 3. SEARCH COMMERCE_PAYMENT REFERENCE LIKE '%992%' ===")
cur.execute("SELECT * FROM commerce_payment WHERE reference LIKE '%992%' OR note LIKE '%992%';")
for p in cur.fetchall():
    print(dict(p))

print("\n=== 4. GL #4 (OUTPUT_GST) ALL ENTRIES ===")
cur.execute('''
SELECT e.id, e.transaction_id, t.voucher_type, t.date, e.debit, e.credit, e.description
FROM ledger_ledgerentry e
JOIN ledger_ledgertransaction t ON e.transaction_id = t.id
WHERE e.account_id = 4
ORDER BY e.id;
''')
gl4_entries = cur.fetchall()
print(f"Total GL #4 Entries: {len(gl4_entries)}")
for e in gl4_entries:
    print("  GL #4 Entry:", dict(e))

print("\n=== 5. CHECK BANK IMPORT LOGS ===")
cur.execute("SELECT * FROM bank_import_logs;")
for r in cur.fetchall():
    print("Import Log:", dict(r))

conn.close()
