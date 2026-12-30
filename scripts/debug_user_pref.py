import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.contrib.auth import get_user_model
from core_settings.models import SettingValue
from core_settings.locale_service import get_user_language_preference, resolve_request_language
from django.test import RequestFactory

User = get_user_model()
u = User.objects.filter(is_superuser=True).first()
print("Superuser:", u.username)

# Check SettingValues for this user
vals = SettingValue.objects.filter(owner=u)
print("SettingValues for user:", [(v.definition.key, v.value) for v in vals])

user_lang = get_user_language_preference(u)
print("get_user_language_preference(u):", user_lang)

rf = RequestFactory()
req = rf.get("/company/")
req.user = u
req.COOKIES["django_language"] = "mr"
res_lang = resolve_request_language(req)
print("Resolved request language with cookie 'mr':", res_lang)

