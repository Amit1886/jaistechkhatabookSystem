import re

files = [
    'jaistechkhatabookSystem/staticfiles/js/pos_terminal.js',
    'jaistechkhatabookSystem/staticfiles/js/scanner.js',
    'jaistechkhatabookSystem/staticfiles/js/smart_reports.js',
]

for fp in files:
    with open(fp, 'r', encoding='utf-8') as f:
        content = f.read()
    calls = re.findall(r'_tr\((?:\"[^\"]+\"|\'[^\']+\')\)', content)
    print(f'{fp}: found {len(calls)} _tr invocations')
    for c in calls[:8]:
        print(f'   {c}')
