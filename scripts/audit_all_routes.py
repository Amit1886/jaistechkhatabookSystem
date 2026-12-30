import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.urls import get_resolver
resolver = get_resolver()

def list_urls(lis, prefix=""):
    routes = []
    for entry in lis:
        if hasattr(entry, "url_patterns"):
            p = prefix + str(entry.pattern)
            routes.extend(list_urls(entry.url_patterns, p))
        else:
            routes.append((prefix + str(entry.pattern), getattr(entry, "name", None)))
    return routes

all_routes = list_urls(resolver.url_patterns)
print(f"Total routes discovered: {len(all_routes)}")

# Group by prefix
prefixes = {}
for pattern, name in all_routes:
    top = pattern.split('/')[0] if '/' in pattern else pattern
    prefixes[top] = prefixes.get(top, 0) + 1

for top, count in sorted(prefixes.items(), key=lambda x: -x[1])[:25]:
    print(f"  {top:<25}: {count} routes")
