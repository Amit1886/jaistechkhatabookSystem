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
cols = [c[1] for c in cursor.fetchall()]
if "is_default" not in cols:
    cursor.execute("ALTER TABLE crm_pipeline ADD COLUMN is_default bool DEFAULT 0")
    print("Added is_default column to crm_pipeline")
if "updated_at" not in cols:
    cursor.execute("ALTER TABLE crm_pipeline ADD COLUMN updated_at datetime NULL")
    print("Added updated_at column to crm_pipeline")

# Also check content_studio_brandkit accent_color if missing
cursor.execute("PRAGMA table_info(content_studio_brandkit)")
cols_bk = [c[1] for c in cursor.fetchall()]
if "accent_color" not in cols_bk:
    cursor.execute("ALTER TABLE content_studio_brandkit ADD COLUMN accent_color varchar(20) DEFAULT '#4f46e5'")
    print("Added accent_color column to content_studio_brandkit")

print("Schema alignment complete.")

