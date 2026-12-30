with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

p_start = text.find('<!-- STEP 5 & ROADMAP STEPS 1-5: INVENTORY HEALTH & SMART REORDER HUB -->')
p_end = text.find('<!-- Real-Time Background Refresh Script (20s cycle) -->')
cluster = text[p_start:p_end]

# Let's count open <div> and close </div> in cluster
open_divs = cluster.count('<div')
close_divs = cluster.count('</div')
print(f"open <div: {open_divs}, close </div: {close_divs}")
