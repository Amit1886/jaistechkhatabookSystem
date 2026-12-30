import re

with open('scripts/check_remediated_trans.py', 'r', encoding='utf-8') as f:
    pass

import scripts.check_remediated_trans as crt
strings = crt.extracted_strings

for lang in ['hi', 'mr', 'gu']:
    po_path = f'locale/{lang}/LC_MESSAGES/django.po'
    with open(po_path, 'r', encoding='utf-8') as f:
        po_content = f.read()
    
    missing = []
    for s in sorted(strings):
        # look for msgid "..."
        pattern = f'msgid "{re.escape(s)}"'
        if not re.search(pattern, po_content):
            missing.append(s)
            
    print(f"[{lang}] Total extracted strings: {len(strings)} | Present: {len(strings) - len(missing)} | Missing: {len(missing)}")
    if missing:
        print(f"  First 10 missing in {lang}: {missing[:10]}")

