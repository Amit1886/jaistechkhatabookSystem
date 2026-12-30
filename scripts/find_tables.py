import sqlite3, json

conn = sqlite3.connect('db.sqlite3')
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%user%';")
print("User tables:", [r[0] for r in cur.fetchall()])
conn.close()
