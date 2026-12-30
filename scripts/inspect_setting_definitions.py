import sys
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from core_settings.models import SettingDefinition, SettingValue

defs = list(SettingDefinition.objects.values('id', 'key', 'label', 'scope', 'default_value'))
print("SettingDefinitions count:", len(defs))
for d in defs:
    print(d)

user_lang_def = SettingDefinition.objects.filter(key='user_language').first()
print("user_language def:", user_lang_def)
if user_lang_def:
    vals = list(SettingValue.objects.filter(definition=user_lang_def).values('id', 'owner__username', 'value'))
    print("SettingValues for user_language:", vals)
