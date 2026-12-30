import os
import sys
import pathlib

# Ensure workspace root is in sys.path
root_dir = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir))

if os.name == "nt":
    os.environ.setdefault("DESKTOP_MODE", "1")
    os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "1")

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')

import django
django.setup()

from django.urls import get_resolver
resolver = get_resolver()

routes = []
def list_urls(patterns, prefix=''):
    for p in patterns:
        if hasattr(p, 'url_patterns'):
            list_urls(p.url_patterns, prefix + str(p.pattern))
        else:
            callback = getattr(p, 'callback', None)
            callback_name = callback.__name__ if callback else 'None'
            routes.append((prefix + str(p.pattern), getattr(p, 'name', None), callback_name))

list_urls(resolver.url_patterns)
print(f"Total registered routes: {len(routes)}")

# Exclude non-frontend endpoints
frontend_routes = []
for r in routes:
    path, name, cb = r
    if path.startswith('admin/') or path.startswith('api/') or path.startswith('__debug__') or path.startswith('static/') or path.startswith('media/'):
        continue
    frontend_routes.append(r)

print(f"Total candidate frontend routes: {len(frontend_routes)}")

# Categorize by top module
modules = {}
for r in frontend_routes:
    top = r[0].split('/')[0] if '/' in r[0] else 'root'
    modules[top] = modules.get(top, 0) + 1

for m, count in sorted(modules.items(), key=lambda x: x[1], reverse=True)[:35]:
    print(f"  {m}: {count} routes")

with open(root_dir / 'scripts' / 'all_frontend_routes.txt', 'w', encoding='utf-8') as f:
    for r in frontend_routes:
        f.write(f"{r[0]} | {r[1]} | {r[2]}\n")

print("Saved all frontend routes to scripts/all_frontend_routes.txt")
