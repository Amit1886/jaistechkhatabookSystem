import sqlite3

con = sqlite3.connect(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\db.sqlite3")
cur = con.cursor()
tables = [t[0] for t in cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'ledger%'").fetchall()]
print("tables:", tables)
con.close()
