with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

import re
matches = list(re.finditer(r'<div[^>]+class=["\'][^"\']*smart-card[^"\']*["\'][^>]*>', text))
for i, m in enumerate(matches):
    print(f"Card {i+1} at index {m.start()} line {text[:m.start()].count(chr(10))+1}")
