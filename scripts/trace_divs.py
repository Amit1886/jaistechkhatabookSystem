with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

p_start = text.find('<!-- STEP 5 & ROADMAP STEPS 1-5: INVENTORY HEALTH & SMART REORDER HUB -->')
p_end = text.find('<!-- Real-Time Background Refresh Script (20s cycle) -->')
cluster = text[p_start:p_end]

lines = cluster.split('\n')
stack = []
for idx, line in enumerate(lines):
    # Find divs
    for part in line.split('<'):
        if part.startswith('div'):
            # Check id or class
            desc = part.split('>')[0][:40]
            stack.append((idx+1, desc))
        elif part.startswith('/div'):
            if stack:
                stack.pop()
            else:
                print(f"Extra closing div at line {idx+1}")

print(f"Remaining unclosed divs in cluster: {len(stack)}")
for line_no, desc in stack:
    print(f"Unclosed div at line {line_no}: <{desc}>")
