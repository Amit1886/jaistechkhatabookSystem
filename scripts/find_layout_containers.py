with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

import re
print("--- Check desktop / mobile / responsive duplicates ---")
for m in re.finditer(r'<div[^>]+class=["\']([^"\']*(?:desktop|mobile|tablet|responsive|layout|view)[^"\']*)["\'][^>]*>', text):
    print(m.group(0)[:100])
