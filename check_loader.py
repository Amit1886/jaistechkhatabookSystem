import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()
from django.db.migrations.loader import MigrationLoader
from django.db import connection
loader = MigrationLoader(connection)
print('Loaded migrations:')
for (app, name) in loader.graph.nodes:
    print(f'  {app}: {name}')