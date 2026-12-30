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
cursor.execute("PRAGMA table_info(content_studio_brandkit)")
cols = cursor.fetchall()
print("Columns in content_studio_brandkit:")
for col in cols:
    print(col[1])

