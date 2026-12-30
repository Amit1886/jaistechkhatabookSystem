import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')

import django
django.setup()

from core.templatetags.enterprise_navigation import NAVIGATION
from django.urls import resolve, reverse

print("Auditing all enterprise navigation items...")
total_items = 0
resolved_items = []
failed_items = []

for section in NAVIGATION:
    sec_title, sec_icon, items = section
    for it in items:
        label, url_name, perm, icon, active = it
        total_items += 1
        try:
            url = reverse(url_name)
            match = resolve(url)
            view_func = match.func
            resolved_items.append({
                'section': sec_title,
                'label': label,
                'url_name': url_name,
                'url': url,
                'view': str(view_func)
            })
        except Exception as e:
            failed_items.append({
                'section': sec_title,
                'label': label,
                'url_name': url_name,
                'error': str(e)
            })

print(f"Total items in NAVIGATION: {total_items}")
print(f"Successfully resolved: {len(resolved_items)}")
print(f"Failed to reverse: {len(failed_items)}")

for r in resolved_items[:20]:
    print(f"[{r['section']}] {r['label']} -> {r['url_name']} ({r['url']})")

if failed_items:
    print("\nFailed items:")
    for f in failed_items:
        print(f"[{f['section']}] {f['label']} -> {f['url_name']} : {f['error']}")
