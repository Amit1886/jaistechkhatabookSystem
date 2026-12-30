import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.conf import locale
from django.utils.translation import get_language_info

codes = ['en', 'hi', 'mr', 'gu', 'pa', 'ta', 'te', 'kn', 'ml', 'or', 'as', 'ur']

print("=== VERIFYING DJANGO LANG_INFO REGISTRATION ===")
all_ok = True
for c in codes:
    try:
        info = get_language_info(c)
        print(f"[{c.upper()}] OK -> Name: {info['name']}, Local: {info['name_local']}, BiDi: {info['bidi']}")
    except Exception as e:
        print(f"[{c.upper()}] FAILED -> {e}")
        all_ok = False

if all_ok:
    print("\nALL 12 REGIONAL & SCRIPT LANGUAGES VERIFIED IN DJANGO LANG_INFO (100% OK)!")

