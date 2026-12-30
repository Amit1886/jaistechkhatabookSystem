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

# 1. Navigation strings
nav_labels = set()
for cat_label, icon, children in NAVIGATION:
    nav_labels.add(cat_label)
    for item_label, target, feature, item_icon, staff_only in children:
        nav_labels.add(item_label)

# 2. Topbar and base UI strings
base_strings = {
    "Dashboard", "Logout", "Main", "Search menu, tools & settings...", "No matching tools found",
    "Select Language", "English", "Hindi", "Marathi", "Gujarati"
}

# 3. Combine with template strings
from scripts.scan_all_apps_trans import all_strings

target_universe = nav_labels.union(base_strings).union(all_strings)
print(f"Total target UI & navigation strings: {len(target_universe)}")

for lang in ['hi', 'mr', 'gu']:
    trans_real._translations = {}
    catalog = trans_real.translation(lang)
    missing = []
    translated = 0
    for s in sorted(target_universe):
        res = catalog.gettext(s)
        if res == s:
            missing.append(s)
        else:
            translated += 1
    print(f"[{lang.upper()}] Translated: {translated}/{len(target_universe)} ({translated/len(target_universe)*100:.1f}%), Missing: {len(missing)}")
    with open(f"scripts/missing_{lang}.txt", "w", encoding="utf-8") as f:
        for m in missing:
            f.write(m + "\n")

