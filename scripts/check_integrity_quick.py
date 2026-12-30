import sqlite3
import os

db_path = r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\db.sqlite3'
con = sqlite3.connect(db_path)
cur = con.cursor()
cur.execute('PRAGMA integrity_check;')
res = cur.fetchall()
print('DB integrity check result:', res)
con.close()
