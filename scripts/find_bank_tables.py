import sqlite3

con = sqlite3.connect("db.sqlite3")
cur = con.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%bank%'")
for r in cur.fetchall():
    print(r[0])
con.close()
