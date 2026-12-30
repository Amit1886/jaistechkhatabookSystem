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
from django.utils import translation

User = get_user_model()
c = Client()
u = User.objects.filter(is_superuser=True).first()
c.force_login(u)

# Check 1: without client cookie, what is LANGUAGE_CODE?
resp = c.get("/")
print("Default GET / LANGUAGE_CODE:", resp.context.get('LANGUAGE_CODE') if resp.context else "No context")

# Check 2: after setlang
c.post("/i18n/setlang/", {"language": "hi", "next": "/"})
print("Cookies after setlang:", c.cookies.get("django_language"))
resp_hi = c.get("/", follow=True)
print("After setlang hi, status code:", resp_hi.status_code)
print("Final URL:", resp_hi.redirect_chain)
print("Templates used:", [t.name for t in resp_hi.templates])
content = resp_hi.content.decode("utf-8")
print("Content length:", len(content))
print("Is 'कंपनी अवलोकन' in content?", "कंपनी अवलोकन" in content)
print("Is 'Company Overview' in content?", "Company Overview" in content)
print("First 300 chars of content:\n", content[:300])
