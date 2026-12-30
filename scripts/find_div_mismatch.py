with open('calendar_local.html', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines[1400:1860], start=1401):
    if '</div>' in l or '<div' in l or 'main-content' in l or 'page-content' in l or 'dashboard-wrap' in l or 'calendar-page' in l:
        print(f'{i}: {l.strip()[:100]}')

