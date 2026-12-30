import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.test import Client

c = Client()
r = c.post("/i18n/setlang/", {"language": "hi", "next": "/"})
print("Status:", r.status_code)
print("Cookies:", c.cookies)
print("Session:", dict(c.session))

