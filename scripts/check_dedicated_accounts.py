import sqlite3

con = sqlite3.connect("db.sqlite3")
cur = con.cursor()
cur.execute("SELECT id, code, name FROM ledger_ledgeraccount WHERE code IN ('1010-HDFC', '1020-KOTAK')")
print("Existing dedicated accounts:", cur.fetchall())
con.close()
