import sys
import os
from pathlib import Path
import shutil
import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.conf import settings

db_path = settings.DATABASES['default']['NAME']
print('Database path:', db_path)
print('Database exists:', os.path.exists(db_path), 'Size:', os.path.getsize(db_path) if os.path.exists(db_path) else 0)

backup_dir = os.path.join(str(BASE_DIR), 'backups')
os.makedirs(backup_dir, exist_ok=True)
timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
backup_path = os.path.join(backup_dir, f'db_backup_step53_{timestamp}.sqlite3')
shutil.copy2(db_path, backup_path)
print('Backup created successfully at:', backup_path)
print('Backup size:', os.path.getsize(backup_path))

