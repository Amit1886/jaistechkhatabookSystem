import os
import sys
import sqlite3
import shutil
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.conf import settings
db_path = str(settings.DATABASES["default"]["NAME"])
print("Active DB path:", db_path)

conn = sqlite3.connect(db_path)
c = conn.cursor()
c.execute("PRAGMA integrity_check;")
res = c.fetchall()
print("Integrity check:", res)
conn.close()

# Backup DB
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
backup_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_appdata", "backups")
os.makedirs(backup_dir, exist_ok=True)
backup_path = os.path.join(backup_dir, f"db_backup_pre_audit_{timestamp}.sqlite3")
shutil.copy2(db_path, backup_path)
print("Safety backup created at:", backup_path)
