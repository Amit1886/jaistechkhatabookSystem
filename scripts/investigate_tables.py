import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.db import connection

c = connection.cursor()
c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%opening%'")
print("Opening tables:", c.fetchall())

c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%bank%'")
print("Bank tables:", c.fetchall())

# Check all tables with 'balance'
c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%balance%'")
print("Balance tables:", c.fetchall())
