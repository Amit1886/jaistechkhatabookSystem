import sqlite3

conn = sqlite3.connect('db.sqlite3')
cur = conn.cursor()
cur.execute("SELECT id, account_number_masked, ifsc_code, account_holder_name FROM bank_import_bankaccount WHERE account_number_masked LIKE '%1088%';")
for r in cur.fetchall():
    print(r)
