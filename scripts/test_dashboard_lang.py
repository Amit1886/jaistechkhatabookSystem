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
from django.contrib.auth import get_user_model

User = get_user_model()
c = Client()
u = User.objects.filter(is_superuser=True).first()
c.force_login(u)

for lang in ["hi", "mr", "gu", "en"]:
    c.post("/i18n/setlang/", {"language": lang, "next": "/accounts/dashboard/"})
    resp = c.get("/accounts/dashboard/", follow=True)
    content = resp.content.decode("utf-8", errors="ignore")
    print(f"\n[{lang.upper()}] /accounts/dashboard/ status={resp.status_code}")
    print("  Has 'कंपनी' (Company):", "कंपनी" in content or "કંપની" in content)
    print("  Has 'विहंगावलोकन' (Overview MR):", "विहंगावलोकन" in content)
    print("  Has 'अवलोकन' (Overview HI):", "अवलोकन" in content)
    print("  Has 'ઝાંખી' (Overview GU):", "ઝાંખી" in content)
    print("  Has 'डॅशबोर्ड' (Dashboard MR):", "डॅशबोर्ड" in content)
    print("  Has 'ડેશબોર્ડ' (Dashboard GU):", "ડેશબોર્ડ" in content)
