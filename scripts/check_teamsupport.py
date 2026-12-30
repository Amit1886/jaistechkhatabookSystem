import os, sys
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")
import django; django.setup()

from django.db import connection
cursor = connection.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%teamsupport%'")
print('teamsupport tables:', cursor.fetchall())

from core_settings import models as cs_models
for attr in dir(cs_models):
    obj = getattr(cs_models, attr)
    if hasattr(obj, '_meta') and 'teamsupport' in getattr(obj._meta, 'db_table', ''):
        print('Found model:', obj, obj._meta.db_table)

