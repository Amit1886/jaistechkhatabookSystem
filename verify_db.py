import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()
from django.db import connection
cursor = connection.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='django_migrations'")
if cursor.fetchone():
    print('django_migrations EXISTS')
    cursor.execute('SELECT * FROM django_migrations')
    for r in cursor.fetchall():
        print(f'  {r}')
else:
    print('django_migrations: MISSING')

cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='accounts_user'")
if cursor.fetchone():
    print('accounts_user EXISTS')
else:
    print('accounts_user: MISSING')

cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='crm_pipeline'")
if cursor.fetchone():
    print('crm_pipeline EXISTS')
else:
    print('crm_pipeline: MISSING')

cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='crm_deal'")
if cursor.fetchone():
    print('crm_deal EXISTS')
else:
    print('crm_deal: MISSING')

cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='crm_customerprofile'")
if cursor.fetchone():
    print('crm_customerprofile EXISTS')
else:
    print('crm_customerprofile: MISSING')