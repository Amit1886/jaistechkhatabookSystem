import os
import re

scan_dirs = ['templates', 'billing', 'commerce', 'khataapp', 'accounts', 'core_settings']
patterns = [
    re.compile(r'href=[\"\'\']/billing/plans/'),
    re.compile(r'href=[\"\'\']/billing/upgrade/'),
    re.compile(r'href=[\"\'\']/billing/plan-management/'),
]
matches = []
for d in scan_dirs:
    for root, _, files in os.walk(d):
        for f in files:
            if f.endswith('.html'):
                fp = os.path.join(root, f)
                with open(fp, 'r', encoding='utf-8', errors='ignore') as s:
                    for lno, line in enumerate(s, 1):
                        for p in patterns:
                            if p.search(line):
                                matches.append(f"{fp}:{lno}: {line.strip()}")
print(f"Matches count: {len(matches)}")
for m in matches:
    print(m)

