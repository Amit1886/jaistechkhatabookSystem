import os
import sys
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")

django.setup()

from core.templatetags.enterprise_navigation import NAVIGATION

print(f"Total navigation categories: {len(NAVIGATION)}")
total_items = 0
for cat, items in NAVIGATION.items():
    print(f"Category: {cat} ({len(items)} items)")
    total_items += len(items)

print(f"Total navigation items: {total_items}")

