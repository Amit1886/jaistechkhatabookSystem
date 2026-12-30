import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")

import django
django.setup()

from django.db import connection
from crm.models import LeadConversion

print("LeadConversion table:", LeadConversion._meta.db_table)
cursor = connection.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'crm_%'")
print("Existing crm tables:", [r[0] for r in cursor.fetchall()])

