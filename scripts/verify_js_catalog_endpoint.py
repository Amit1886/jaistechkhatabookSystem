import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.test import RequestFactory
from django.views.i18n import JavaScriptCatalog

rf = RequestFactory()
view = JavaScriptCatalog.as_view()

for lang in ["en", "hi", "mr", "gu"]:
    req = rf.get("/jsi18n/")
    req.LANGUAGE_CODE = lang
    resp = view(req)
    js_content = resp.content.decode("utf-8")
    has_gettext = "django.gettext" in js_content
    catalog_entries_count = js_content.count('": "')
    print(f"[{lang.upper()}] JavaScriptCatalog -> HTTP {resp.status_code} | Bytes: {len(js_content)} | django.gettext defined: {has_gettext} | Catalog entries count: ~{catalog_entries_count}")

