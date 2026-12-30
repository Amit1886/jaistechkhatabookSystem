import os
import glob
import re

root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
all_templates = []
for p in glob.glob(os.path.join(root_dir, '**', '*.html'), recursive=True):
    rel = os.path.relpath(p, root_dir)
    all_templates.append(rel)

archive_templates = [t for t in all_templates if t.startswith('archive')]
venv_templates = [t for t in all_templates if t.startswith('.venv')]
live_templates = [t for t in all_templates if not t.startswith('archive') and not t.startswith('.venv')]

print(f"Total HTML files found: {len(all_templates)}")
print(f"Archive HTML: {len(archive_templates)}")
print(f"Venv HTML: {len(venv_templates)}")
print(f"Live HTML: {len(live_templates)}")

app_counts = {}
for t in live_templates:
    parts = t.replace('\\', '/').split('/')
    app = parts[0]
    app_counts[app] = app_counts.get(app, 0) + 1

print("\nLive templates per top-level folder:")
for app, count in sorted(app_counts.items(), key=lambda x: -x[1]):
    print(f"  {app}: {count}")

i18n_loaded = 0
trans_count_total = 0
templates_with_trans = 0
details = []

for t in live_templates:
    try:
        with open(os.path.join(root_dir, t), 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            has_i18n = ('{% load i18n %}' in content) or ('load i18n' in content)
            c = len(re.findall(r'{%\s*trans\s+[\'\"]', content)) + len(re.findall(r'{%\s*blocktrans', content))
            if has_i18n:
                i18n_loaded += 1
            if c > 0:
                templates_with_trans += 1
                trans_count_total += c
            details.append({
                'path': t.replace('\\', '/'),
                'has_i18n': has_i18n,
                'trans_count': c
            })
    except Exception as e:
        pass

print(f"\nLive templates with i18n loaded: {i18n_loaded}/{len(live_templates)}")
print(f"Live templates with trans tags: {templates_with_trans}/{len(live_templates)}")
print(f"Total trans tags in live templates: {trans_count_total}")

