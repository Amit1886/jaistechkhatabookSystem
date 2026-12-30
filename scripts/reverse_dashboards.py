import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.urls import reverse

for r in ["accounts:dashboard", "accounts:role_dashboard", "smart_bi:business_health_dashboard", "company:overview"]:
    try:
        print(f"{r} -> {reverse(r)}")
    except Exception as e:
        print(f"{r} -> ERR: {e}")

