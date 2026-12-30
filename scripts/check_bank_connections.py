import sqlite3

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print("--- CONNECTIONS ---")
cur.execute("SELECT * FROM bank_import_bankconnection WHERE id IN (SELECT connection_id FROM bank_import_bankaccount WHERE id IN (5, 6, 17));")
for r in cur.fetchall():
    print(dict(r))

print("\n--- CONNECTED BANKS ---")
cur.execute("SELECT * FROM bank_import_connectedbank WHERE id IN (SELECT bank_id FROM bank_import_bankconnection WHERE id IN (SELECT connection_id FROM bank_import_bankaccount WHERE id IN (5, 6, 17)));")
for r in cur.fetchall():
    print(dict(r))
