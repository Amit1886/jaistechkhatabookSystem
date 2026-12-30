import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")

import django
django.setup()

from django.db import connection

cursor = connection.cursor()
cursor.execute("PRAGMA table_info(crm_pipeline)")
print("Columns in crm_pipeline:")
for col in cursor.fetchall():
    print(col[1])

