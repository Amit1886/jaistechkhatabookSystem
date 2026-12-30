import os
base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(base, 'locale', 'hi', 'LC_MESSAGES', 'django.po'), 'r', encoding='utf-8') as f:
    text = f.read()

import re
matches = re.findall(r'msgid\s+"([^"]+)"\s*\nmsgstr\s+"([^"]*)"', text)
print('Total PO entries:', len(matches))
untranslated = [m[0] for m in matches if not m[1]]
print('Untranslated in PO:', len(untranslated))
if untranslated:
    print('Sample untranslated:', untranslated[:5])
