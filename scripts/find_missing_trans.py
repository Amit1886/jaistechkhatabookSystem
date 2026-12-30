import os, re
base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
po_path = os.path.join(base, 'locale', 'hi', 'LC_MESSAGES', 'django.po')

with open(po_path, 'r', encoding='utf-8') as f:
    po_content = f.read()

# Collect all trans strings in templates
trans_set = set()
for root, _, files in os.walk(os.path.join(base, 'templates')):
    for f in files:
        if f.endswith('.html'):
            with open(os.path.join(root, f), 'r', encoding='utf-8', errors='ignore') as tf:
                txt = tf.read()
                matches = re.findall(r'\{%\s*trans\s+[\'"]([^\'"]+)[\'"]', txt)
                trans_set.update(matches)

# Also collect from smart_dashboard, commerce, portal, storefront templates
for app in ['smart_dashboard', 'commerce', 'portal', 'storefront', 'enterprise_control_center', 'content_studio']:
    app_tmpl = os.path.join(base, app, 'templates')
    if os.path.exists(app_tmpl):
        for root, _, files in os.walk(app_tmpl):
            for f in files:
                if f.endswith('.html'):
                    with open(os.path.join(root, f), 'r', encoding='utf-8', errors='ignore') as tf:
                        txt = tf.read()
                        matches = re.findall(r'\{%\s*trans\s+[\'"]([^\'"]+)[\'"]', txt)
                        trans_set.update(matches)

print(f'Total unique trans tags discovered in templates: {len(trans_set)}')

existing_ids = set(re.findall(r'msgid\s+"([^"]+)"', po_content))
missing = [s for s in sorted(trans_set) if s not in existing_ids and s.strip()]
print(f'Total strings in templates missing from django.po: {len(missing)}')
print('Sample missing strings:')
for m in missing[:20]:
    print(f'  "{m}"')

