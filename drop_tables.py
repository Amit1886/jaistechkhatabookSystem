import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()
from django.db import connection
cursor = connection.cursor()
# Drop all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
for t in tables:
    print('Dropping:', t[0])
    cursor.execute(f'DROP TABLE IF EXISTS {t[0]}')
print('Done')