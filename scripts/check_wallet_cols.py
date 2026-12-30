import sqlite3

con = sqlite3.connect("db.sqlite3")
cur = con.cursor()
cur.execute("PRAGMA table_info(wallet_wallet)")
print("wallet_wallet columns:", [r[1] for r in cur.fetchall()])
con.close()
