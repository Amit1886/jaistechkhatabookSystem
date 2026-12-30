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

labels = set()
for cat_label, icon, children in NAVIGATION:
    labels.add(cat_label)
    for item_label, target, feature, item_icon, staff_only in children:
        labels.add(item_label)

print(f"Total unique sidebar navigation labels: {len(labels)}")
for l in sorted(list(labels)):
    print(f"- {l}")
