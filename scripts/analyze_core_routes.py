import re
import pathlib

root = pathlib.Path('.')
routes_file = root / 'scripts' / 'all_frontend_routes.txt'
with open(routes_file, 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f"Total lines in all_frontend_routes: {len(lines)}")
# Filter out superadmin and show module breakdowns
clean_routes = []
for line in lines:
    parts = line.strip().split(' | ')
    if len(parts) == 3:
        path, name, cb = parts
        if not path.startswith('superadmin/'):
            clean_routes.append((path, name, cb))

print(f"User-facing frontend routes (excluding superadmin): {len(clean_routes)}")

# Categorize
by_mod = {}
for path, name, cb in clean_routes:
    top = path.split('/')[0] if '/' in path else 'root'
    by_mod.setdefault(top, []).append((path, name, cb))

for mod, rlist in sorted(by_mod.items(), key=lambda x: len(x[1]), reverse=True):
    print(f"\n--- Module: {mod} ({len(rlist)} routes) ---")
    for p, n, c in rlist[:8]:
        print(f"  {p} [name={n}] (cb={c})")

