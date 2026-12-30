import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()
from django.db import connection
print("Connection:", connection)
print("Database:", connection.settings_dict['NAME'])
print("Vendor:", connection.vendor)

# Check if it's the right file
import sqlite3
conn = sqlite3.connect(connection.settings_dict['NAME'])
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print(f"\nDirect SQLite Total tables: {len(tables)}")
for t in tables:
    print(f"  {t[0]}")
conn.close()