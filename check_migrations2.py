import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()
from django.db import connection
cursor = connection.cursor()
cursor.execute("SELECT * FROM django_migrations")
rows = cursor.fetchall()
for r in rows:
    print(r)