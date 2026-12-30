import re

with open('jaistechkhatabookSystem/staticfiles/js/pos_terminal.js', 'r', encoding='utf-8') as f:
    text = f.read()

assignments = re.findall(r'(?:textContent|innerText|innerHTML)\s*=\s*["\']([^"\']+)["\']', text)
print('Direct DOM text assignments in pos_terminal.js:', len(assignments))
for a in assignments[:20]:
    print('  ', a)

