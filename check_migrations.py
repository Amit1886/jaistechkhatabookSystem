import sqlite3
conn = sqlite3.connect('db.sqlite3')
cursor = conn.cursor()
cursor.execute("SELECT * FROM django_migrations")
rows = cursor.fetchall()
for r in rows:
    print(r)
conn.close()