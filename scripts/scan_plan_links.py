import os
import re

PATTERNS = [re.compile(r'choose-plan'), re.compile(r'choose_plan'), re.compile(r'/billing/plans/'), re.compile(r'billing:plans')]
results = []
scan_dirs = ['billing', 'core', 'core_settings', 'templates', 'apps', 'commerce']

for sdir in scan_dirs:
    for root, dirs, files in os.walk(sdir):
        for f in files:
            if f.endswith(('.py', '.html')):
                filepath = os.path.join(root, f)
                try:
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as fp:
                        for lno, line in enumerate(fp, 1):
                            for p in PATTERNS:
                                if p.search(line):
                                    results.append(f"{filepath}:{lno}: {line.strip()[:100]}")
                                    break
                except Exception:
                    pass

print(f"Total occurrences found: {len(results)}")
for r in results:
    print(r)

