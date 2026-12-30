import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.conf import settings
import django.conf.locale
from django.utils.translation import get_language_info

print("settings.LANGUAGES:", settings.LANGUAGES)
print("has gu in django.conf.locale:", hasattr(django.conf.locale, 'gu'))

try:
    print("get_language_info('gu'):", get_language_info('gu'))
except Exception as e:
    print("get_language_info('gu') ERROR:", e)

try:
    print("get_language_info('mr'):", get_language_info('mr'))
except Exception as e:
    print("get_language_info('mr') ERROR:", e)

