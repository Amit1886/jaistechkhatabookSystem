with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

# Indices:
p_start = text.find('<!-- STEP 5 & ROADMAP STEPS 1-5: INVENTORY HEALTH & SMART REORDER HUB -->')
p_end = text.find('<!-- Real-Time Background Refresh Script (20s cycle) -->')

print(f"p_start: {p_start}, p_end: {p_end}")
cluster = text[p_start:p_end]
print(f"Cluster length: {len(cluster)} characters, {cluster.count(chr(10))} lines")
