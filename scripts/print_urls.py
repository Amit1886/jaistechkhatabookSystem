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

print("language_readiness_dashboard:", reverse('core_settings:language_readiness_dashboard'))
print("translation_dashboard:", reverse('core_settings:translation_dashboard'))
print("company:overview:", reverse('company:overview'))

