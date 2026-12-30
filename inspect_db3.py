import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()
from django.conf import settings
print("settings.DATABASES:", settings.DATABASES)

# Also check the actual file
import os
db_path = settings.DATABASES['default']['NAME']
print(f"\nDatabase path: {db_path}")
print(f"File exists: {os.path.exists(db_path)}")
if os.path.exists(db_path):
    print(f"File size: {os.path.getsize(db_path)}")

# Check both files
db1 = "C:\\Users\\hp\\Pictures\\gethub project\\jaistechkhatabookSystem\\db.sqlite3"
db2 = "C:\\Users\\hp\\Pictures\\gethub project\\jaistechkhatabookSystem\\_appdata\\Billentra\\db.sqlite3"
print(f"\ndb1 exists: {os.path.exists(db1)}, size: {os.path.getsize(db1) if os.path.exists(db1) else 'N/A'}")
print(f"db2 exists: {os.path.exists(db2)}, size: {os.path.getsize(db2) if os.path.exists(db2) else 'N/A'}")

import sqlite3
for db in [db1, db2]:
    if os.path.exists(db):
        conn = sqlite3.connect(db)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        print(f"\n{db} tables: {len(tables)}")
        for t in tables:
            print(f"  {t[0]}")
        conn.close()