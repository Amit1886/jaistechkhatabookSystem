import sqlite3

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print("=== 1. TRIAL BALANCE RECALCULATION & FILTER INVESTIGATION ===")
# Total of ALL entries in ledger_ledgerentry
cur.execute("SELECT COUNT(*), SUM(debit), SUM(credit) FROM ledger_ledgerentry;")
cnt, dr, cr = cur.fetchone()
print(f"ALL ENTRIES: Count={cnt}, Total Dr={dr}, Total Cr={cr}, Diff={dr-cr}")

# Check by transaction owner / company / date
cur.execute('''
SELECT t.owner_id, u.username, COUNT(e.id), SUM(e.debit), SUM(e.credit)
FROM ledger_ledgerentry e
JOIN ledger_ledgertransaction t ON e.transaction_id = t.id
JOIN users_customuser u ON t.owner_id = u.id
GROUP BY t.owner_id;
''')
print("\nBy Transaction Owner:")
for r in cur.fetchall():
    print(dict(r))

# Check by year/date range
cur.execute('''
SELECT strftime('%Y', t.date) as yr, COUNT(e.id), SUM(e.debit), SUM(e.credit)
FROM ledger_ledgerentry e
JOIN ledger_ledgertransaction t ON e.transaction_id = t.id
GROUP BY yr;
''')
print("\nBy Year:")
for r in cur.fetchall():
    print(dict(r))

# Check what filter produces ~163,997.72 or ~164k
cur.execute('''
SELECT t.voucher_type, COUNT(e.id), SUM(e.debit), SUM(e.credit)
FROM ledger_ledgerentry e
JOIN ledger_ledgertransaction t ON e.transaction_id = t.id
GROUP BY t.voucher_type;
''')
print("\nBy Voucher Type:")
for r in cur.fetchall():
    print(dict(r))

# Check by Account Type (Asset, Liability, Equity, Revenue, Expense)
cur.execute('''
SELECT a.account_type, COUNT(e.id), SUM(e.debit), SUM(e.credit)
FROM ledger_ledgerentry e
JOIN ledger_ledgeraccount a ON e.account_id = a.id
GROUP BY a.account_type;
''')
print("\nBy Account Type:")
for r in cur.fetchall():
    print(dict(r))

# Check if there is a company/branch filter or specific trial balance query in reports/views.py
conn.close()
