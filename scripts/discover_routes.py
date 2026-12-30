import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "1")

import django
django.setup()

from django.conf import settings
from django.urls import get_resolver
from django.urls.resolvers import URLPattern, URLResolver

print("=== INSTALLED APPS ===")
for app in settings.INSTALLED_APPS:
    print(f"APP: {app}")

resolver = get_resolver()

def extract_patterns(urlpatterns, prefix=""):
    results = []
    for p in urlpatterns:
        if isinstance(p, URLPattern):
            full_pattern = prefix + str(p.pattern)
            name = p.name or ""
            callback = getattr(p.callback, '__name__', str(p.callback))
            results.append((full_pattern, name, callback))
        elif isinstance(p, URLResolver):
            sub_prefix = prefix + str(p.pattern)
            results.extend(extract_patterns(p.url_patterns, sub_prefix))
    return results

patterns = extract_patterns(resolver.url_patterns)
print(f"\nTOTAL ROUTES DISCOVERED: {len(patterns)}")

with open("discovered_routes.txt", "w", encoding="utf-8") as f:
    for pat, name, cb in sorted(patterns, key=lambda x: x[0]):
        f.write(f"{pat} | {name} | {cb}\n")

print("Saved routes to discovered_routes.txt")
