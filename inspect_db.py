import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()
from django.db import connection
cursor = connection.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print(f"Total tables: {len(tables)}")
for t in tables:
    print(f"  {t[0]}")

# Check django_migrations
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='django_migrations'")
if cursor.fetchone():
    print("\ndjango_migrations EXISTS")
    cursor.execute("SELECT * FROM django_migrations")
    rows = cursor.fetchall()
    for r in rows:
        print(f"  {r}")
else:
    print("\ndjango_migrations: MISSING")

# Check accounts_user
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='accounts_user'")
if cursor.fetchone():
    print("\naccounts_user EXISTS")
else:
    print("\naccounts_user: MISSING")

# Check auth_user
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='auth_user'")
if cursor.fetchone():
    print("\nauth_user EXISTS")
else:
    print("\nauth_user: MISSING")