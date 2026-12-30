import sqlite3
import os

db_path = os.path.join('_appdata', 'Billentra', 'db.sqlite3')
if not os.path.exists(db_path):
    db_path = 'db.sqlite3'
    
conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute("PRAGMA table_info(crm_deal)")
cols = cursor.fetchall()
print("crm_deal columns:", [c[1] for c in cols])
conn.close()
