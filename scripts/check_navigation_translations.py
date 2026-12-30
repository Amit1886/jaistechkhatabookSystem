import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from core.templatetags.enterprise_navigation import NAVIGATION
from django.utils.translation import trans_real

labels = set()
for cat_label, icon, children in NAVIGATION:
    labels.add(cat_label)
    for item_label, target, feature, item_icon, staff_only in children:
        labels.add(item_label)

languages = ['hi', 'mr', 'gu']

for lang in languages:
    trans_real._translations = {}
    catalog = trans_real.translation(lang)
    missing = []
    translated = 0
    for l in sorted(labels):
        res = catalog.gettext(l)
        if res == l:
            missing.append(l)
        else:
            translated += 1
    print(f"[{lang.upper()}] Translated: {translated}/{len(labels)} ({translated/len(labels)*100:.1f}%), Missing: {len(missing)}")
    if missing:
        print(f"  Missing in {lang}: {missing[:10]}... (total {len(missing)})")

