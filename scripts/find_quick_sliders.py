with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

import re
matches = list(re.finditer(r'<div[^>]+class=["\']quick-slider["\'][^>]*>', text))
print(f"Total quick-slider: {len(matches)}")
for m in matches:
    start = max(0, m.start() - 300)
    snippet = text[start:m.start()].replace('\n', ' ')
    line = text[:m.start()].count('\n') + 1
    print(f"Line {line}: {snippet[-120:]}")
