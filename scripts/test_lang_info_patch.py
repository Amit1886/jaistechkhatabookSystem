import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

import django.conf.locale
from django.conf import locale
from django.utils.translation import get_language_info

print("Existing 'gu' in locale.LANG_INFO:", 'gu' in locale.LANG_INFO)

# Register Gujarati in django.conf.locale.LANG_INFO if missing
locale.LANG_INFO['gu'] = {
    'bidi': False,
    'code': 'gu',
    'name': 'Gujarati',
    'name_local': 'ગુજરાતી',
}

print("Testing get_language_info('gu') after registration:")
print(get_language_info('gu'))

