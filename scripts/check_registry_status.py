import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from core_settings.language_registry import _GLOBAL_LANGUAGE_REGISTRY, get_enabled_languages, is_language_enabled

print("Enabled languages in registry:", [l.code for l in get_enabled_languages()])
mr = _GLOBAL_LANGUAGE_REGISTRY.get("mr")
gu = _GLOBAL_LANGUAGE_REGISTRY.get("gu")
print(f"MR enabled: {mr.enabled if mr else 'Missing'}")
print(f"GU enabled: {gu.enabled if gu else 'Missing'}")

