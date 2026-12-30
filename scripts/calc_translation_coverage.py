import os
import re

base_dir = 'C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem'
dirs_to_scan = ['templates', 'portal', 'storefront', 'billing', 'commerce', 'crm', 'accounts', 'core_settings', 'enterprise_control_center', 'content_studio']
discovered_strings = set()

for d in dirs_to_scan:
    p = os.path.join(base_dir, d)
    if os.path.exists(p):
        for root, _, files in os.walk(p):
            for f in files:
                if f.endswith('.html'):
                    try:
                        with open(os.path.join(root, f), 'r', encoding='utf-8', errors='ignore') as fl:
                            c = fl.read()
                            matches = re.findall(r'\{%\s*trans\s+[\'"]([^\'"]+)[\'"]', c)
                            discovered_strings.update(matches)
                    except Exception:
                        pass

with open('C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/locale/hi/LC_MESSAGES/django.po', 'r', encoding='utf-8') as f:
    po_text = f.read()

po_msgids = set(re.findall(r'msgid\s+[\'"]([^\'"]+)[\'"]', po_text))
po_msgids.discard('')  # Remove header

translated = [s for s in discovered_strings if s in po_msgids]
untranslated = [s for s in discovered_strings if s not in po_msgids]

print(f"TOTAL_DISCOVERED_TEMPLATE_STRINGS: {len(discovered_strings)}")
print(f"PO_TOTAL_MSGIDS: {len(po_msgids)}")
print(f"TRANSLATED_IN_PO: {len(translated)}")
print(f"UNTRANSLATED_IN_PO: {len(untranslated)}")
print(f"COVERAGE_PERCENTAGE: {(len(translated) / len(discovered_strings) * 100):.2f}%")
print(f"SAMPLE_UNTRANSLATED: {sorted(untranslated)[:15]}")

