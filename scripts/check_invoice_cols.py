import sqlite3

con = sqlite3.connect("db.sqlite3")
cur = con.cursor()
cur.execute("PRAGMA table_info(commerce_invoice)")
cols = [r[1] for r in cur.fetchall()]
print("commerce_invoice columns:", cols)
con.close()
