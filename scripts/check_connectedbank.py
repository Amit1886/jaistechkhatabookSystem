import sqlite3

con = sqlite3.connect("db.sqlite3")
cur = con.cursor()
cur.execute("PRAGMA table_info(bank_import_connectedbank)")
print("connectedbank cols:", [c[1] for c in cur.fetchall()])
cur.execute("SELECT * FROM bank_import_connectedbank")
print("connectedbank rows:", cur.fetchall())
con.close()
