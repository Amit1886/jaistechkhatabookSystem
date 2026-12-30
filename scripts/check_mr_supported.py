import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from core_settings.locale_service import is_supported_language
from django.conf import settings

print("is_supported_language('mr'):", is_supported_language('mr'))
print("settings.LANGUAGE_COOKIE_NAME:", getattr(settings, "LANGUAGE_COOKIE_NAME", "django_language"))

